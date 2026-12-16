"""Equipe da Vantia no Console: login próprio (fora das empresas clientes) e verificação em duas
etapas obrigatória: no primeiro acesso a pessoa já configura o app autenticador.

`entrar`, `confirmar_codigo` e `criar_iniciais` rodam sem transação aberta (login e subida) e abrem a
própria como SISTEMA; as demais rodam na transação SISTEMA da rota do Console.

Entrada devolvida no login: {token, desafio, configurar, segredo, qrSvg, trocarSenha}.
token = sessão pronta; desafio = pedir o código; configurar = primeiro acesso, mostrar o QR.
"""
from __future__ import annotations

import logging
import os

from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError

from vantia.config import config
from vantia.modulos.comum import qrcode
from vantia.modulos.console import auditoria
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import ip_atual, operador
from vantia.nucleo.comum import agora
from vantia.nucleo.db import como_sistema, db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.seguranca import limite

log = logging.getLogger("vantia.console")

_MSG_TENTATIVAS = "Muitas tentativas. Espere 15 minutos."
_MSG_TEMPO = "O tempo acabou. Entre de novo."


def _exigir_2fa() -> bool:
    """VANTIA_CONSOLE_EXIGIR_2FA=false desliga a verificação em duas etapas do Console (entra só com a
    senha), e só quando VANTIA_URL_PUBLICA é localhost: em produção a variável é ignorada."""
    desligar = os.environ.get("VANTIA_CONSOLE_EXIGIR_2FA", "true").strip().lower() == "false"
    return not (desligar and seguranca._local(config().url_publica))


def _da_plataforma(email: str | None) -> bool:
    """Operador da lista VANTIA_PLATAFORMA_ADMINS (os donos do Console)."""
    return (email or "").strip().lower() in {e.strip().lower() for e in config().plataforma_admins.split(",") if e.strip()}


def _alvo(o) -> str:
    return f"{o['nome']} ({o['email']})"


def _entrada(token=None, desafio=None, configurar=None, segredo=None, qr_svg=None, trocar_senha=False) -> dict:
    return {"token": token, "desafio": desafio, "configurar": configurar, "segredo": segredo, "qrSvg": qr_svg,
            "trocarSenha": trocar_senha}


def _dto(o) -> dict:
    return {"id": o["id"], "nome": o["nome"], "email": o["email"], "ativo": o["ativo"], "doisFatores": o["totp_ativo"],
            "ultimoAcesso": o["ultimo_acesso"], "trocarSenha": o["trocar_senha"]}


def criar_iniciais() -> None:
    """Primeiro acesso ao Console: cada e-mail de VANTIA_PLATAFORMA_ADMINS vira operador (só se ainda não
    existir).

    O operador NUNCA herda nada do CRM (nem a senha de um usuário de mesmo e-mail: o cadastro do CRM é
    aberto, e quem se cadastrasse antes com o e-mail definiria a senha do Console). Ele nasce com senha
    provisória e troca obrigatória (o servidor recusa o resto do Console até trocar):
    - VANTIA_CONSOLE_SENHA_INICIAL, se definida, é essa provisória;
    - senão é gerada uma aleatória que NÃO é escrita em lugar nenhum (nem no log). Para obter uma, rode
      no servidor:  docker compose exec api python -m vantia.modulos.console.terminal senha <e-mail>
      (mostra a senha provisória uma vez, no seu terminal; ver console/terminal.py).
    """
    iniciais = [e.strip().lower() for e in config().plataforma_admins.split(",") if e.strip()]
    if not iniciais:
        return
    senha_inicial = os.environ.get("VANTIA_CONSOLE_SENHA_INICIAL", "")
    with como_sistema() as s:
        for email in iniciais:
            if s.execute(text("select count(*) from operadores where lower(email) = :e"), {"e": email}).scalar_one() > 0:
                continue
            if senha_inicial.strip():
                hash_ = seguranca.hash_senha(senha_inicial)
                log.warning("Console Vantia: operador %s criado com a senha de VANTIA_CONSOLE_SENHA_INICIAL "
                            "(provisória: o Console exige a troca no primeiro acesso).", seguranca.mascarar_email(email))
            else:
                hash_ = seguranca.hash_senha(seguranca.senha_provisoria())
                log.warning("Console Vantia: operador %s criado com uma senha provisória aleatória, que não é registrada. "
                            "Para receber uma, rode no servidor: docker compose exec api python -m "
                            "vantia.modulos.console.terminal senha <e-mail>", seguranca.mascarar_email(email))
            s.execute(text("insert into operadores (nome, email, senha_hash, trocar_senha, criado_em) values (:n, :e, :h, true, :a)"),
                      {"n": email.split("@")[0], "e": email, "h": hash_, "a": agora()})
            auditoria.registrar(None, "Subida da API", "OPERADOR_CRIADO", email, "Da lista VANTIA_PLATAFORMA_ADMINS")


# ---------------------------------------------------------------- login


def entrar(email: str | None, senha: str | None) -> dict:
    """Senha certa não basta: sai daqui um passo intermediário (desafio do código, ou a configuração
    do app no primeiro acesso), amarrado a ESTE login: o banco guarda o identificador do último passo
    emitido para o operador, e ele vale uma vez. O segredo do app só é entregue depois da senha certa,
    e só enquanto o operador não tem a verificação ligada (operador novo ou com o 2FA zerado, as duas
    coisas registradas na auditoria do Console)."""
    e = "" if email is None else email.strip().lower()
    ip = ip_atual()
    if limite.tentativa_bloqueada("op", e, ip):
        raise NegocioException(429, _MSG_TENTATIVAS)
    entrada, quem, entrou = None, None, False
    with como_sistema() as s:
        o = s.execute(text("select * from operadores where lower(email) = :e"), {"e": e}).mappings().first()
        # Com e-mail inexistente confere contra um hash de mentira: a resposta demora o mesmo.
        ok = seguranca.senha_confere(senha, seguranca.HASH_FALSO if o is None else o["senha_hash"])
        if o is not None:
            quem = (o["id"], o["nome"])
        if o is not None and ok and o["ativo"]:
            id_, trocar = o["id"], o["trocar_senha"]
            if seguranca.hash_fraco(o["senha_hash"]):
                s.execute(text("update operadores set senha_hash = :h where id = :i"), {"h": seguranca.hash_senha(senha), "i": id_})
            if not _exigir_2fa():
                # Desligado por configuração (VANTIA_CONSOLE_EXIGIR_2FA=false, só em localhost): entra só com a senha.
                s.execute(text("update operadores set ultimo_acesso = :a where id = :i"), {"a": agora(), "i": id_})
                entrada = _entrada(token=seguranca.jwt_gerar_operador(id_, o["sessao_versao"]), trocar_senha=trocar)
                entrou = True
            else:
                jti = seguranca.aleatorio(16)
                if not o["totp_ativo"]:
                    # Primeiro acesso: só libera depois de confirmar um código. Enquanto a configuração não é
                    # concluída o segredo é o MESMO a cada tentativa: quem já leu o QR code no app e voltou ao
                    # login (errou o código, fechou a aba) não fica com uma entrada morta no autenticador.
                    segredo = None
                    if o["totp_segredo"]:
                        try:
                            segredo = seguranca.decifrar(o["totp_segredo"])
                        except Exception:  # noqa: BLE001  cofre trocado: gera outro
                            segredo = None
                    segredo = segredo or seguranca.totp_novo_segredo()
                    s.execute(text("update operadores set totp_segredo = :s, desafio = :d where id = :i"),
                              {"s": seguranca.cifrar(segredo), "d": seguranca.sha256_hex(jti), "i": id_})
                    entrada = _entrada(configurar=seguranca.jwt_gerar_etapa_operador(id_, "op-configurar", jti), segredo=segredo,
                                       qr_svg=qrcode.svg(seguranca.totp_uri(segredo, e, "Vantia Console")), trocar_senha=trocar)
                else:
                    s.execute(text("update operadores set desafio = :d where id = :i"), {"d": seguranca.sha256_hex(jti), "i": id_})
                    entrada = _entrada(desafio=seguranca.jwt_gerar_etapa_operador(id_, "op-2fa", jti), trocar_senha=trocar)
    if entrada is None:
        limite.tentativa_falhou("op", e, ip)
        if quem is not None:
            auditoria.registrar(*quem, "LOGIN_FALHOU")
        raise NegocioException(401, "E-mail ou senha incorretos.")
    limite.tentativa_ok("op", e, ip)
    if entrou:
        auditoria.registrar(*quem, "LOGIN", None, "Sem verificação em duas etapas (desligada por configuração)")
    return entrada


def confirmar_codigo(desafio: str | None, codigo: str | None, configurando: bool) -> dict:
    """O passo vale uma vez (e só o último emitido) e o mesmo código do app não é aceito duas vezes."""
    try:
        id_, jti = seguranca.jwt_ler_etapa_operador(desafio or "", "op-configurar" if configurando else "op-2fa")
    except Exception:  # noqa: BLE001
        raise NegocioException(401, _MSG_TEMPO) from None
    chave = f"op2fa:{id_}"
    if limite.bloqueado(chave):
        raise NegocioException(429, _MSG_TENTATIVAS)
    confere = False
    with como_sistema() as s:
        o = s.execute(text("select * from operadores where id = :i for update"), {"i": id_}).mappings().first()
        if o is None or not o["ativo"]:
            raise NegocioException(401, "Acesso desativado.")
        # O passo tem de ser o deste login e do tipo certo: configurar só vale para quem ainda não tem o app.
        if o["desafio"] != seguranca.sha256_hex(jti) or bool(o["totp_ativo"]) == configurando:
            raise NegocioException(401, _MSG_TEMPO)
        passo = seguranca.totp_passo(seguranca.decifrar(o["totp_segredo"]), codigo, o["totp_ultimo_passo"])
        if passo is not None:
            confere = True
            s.execute(text("update operadores set totp_ativo = true, totp_ultimo_passo = :p, desafio = null, ultimo_acesso = :a "
                           "where id = :i"), {"p": passo, "a": agora(), "i": id_})
    if not confere:
        limite.registrar_falha(chave)
        auditoria.registrar(o["id"], o["nome"], "LOGIN_2FA_FALHOU")
        raise NegocioException(401, "Código não confere.")
    limite.limpar_falhas(chave)
    if configurando:
        auditoria.registrar(o["id"], o["nome"], "2FA_CONFIGURADA")
    auditoria.registrar(o["id"], o["nome"], "LOGIN")
    return _entrada(token=seguranca.jwt_gerar_operador(id_, o["sessao_versao"]), trocar_senha=o["trocar_senha"])


# ---------------------------------------------------------------- equipe Vantia


def eu() -> dict:
    o = db().execute(text("select * from operadores where id = :i"), {"i": operador().id}).mappings().one()
    return _dto(o)


def listar() -> list[dict]:
    return [_dto(o) for o in db().execute(text("select * from operadores order by ativo desc, lower(nome)")).mappings()]


def criar(nome: str | None, email: str | None) -> dict:
    """Devolve {operador, senhaProvisoria}: a senha aparece só agora."""
    if nome is None or not nome.strip() or email is None or "@" not in email:
        raise invalido("Informe nome e e-mail.")
    p = seguranca.senha_provisoria()
    try:
        with db().begin_nested():  # se o e-mail já existe, desfaz só este insert
            o = db().execute(text(
                "insert into operadores (nome, email, senha_hash, trocar_senha, criado_em) values (:n, :e, :h, true, :a) "
                "returning *"), {"n": nome.strip(), "e": email.strip().lower(), "h": seguranca.hash_senha(p), "a": agora()}).mappings().one()
    except (IntegrityError, DataError):
        raise conflito("Este e-mail já está na equipe.") from None
    auditoria.anotar("OPERADOR_CRIADO", _alvo(o))
    return {"operador": _dto(o), "senhaProvisoria": p}


def _buscar_para_mexer(id_: int, oque: str):
    """O operador alvo, com a linha travada. Quem está em VANTIA_PLATAFORMA_ADMINS (os donos do Console)
    só tem o acesso mexido por ele mesmo ou pelo comando do servidor (console/terminal.py): um operador
    comum, ou uma conta de operador tomada, não tira o dono do Console."""
    o = db().execute(text("select * from operadores where id = :i for update"), {"i": id_}).mappings().first()
    if o is None:
        raise NegocioException.nao_encontrado("Operador")
    if o["id"] != operador().id and _da_plataforma(o["email"]):
        raise NegocioException(403, f"Não dá para {oque} de um administrador da plataforma pelo Console: "
                               "só ele mesmo, ou o comando do servidor.")
    return o


def _ativos() -> int:
    return db().execute(text("select count(*) from operadores where ativo = true")).scalar_one()


def ativar(id_: int, ativo: bool) -> None:
    """Desativar derruba as sessões do operador (do Console e as de suporte que ele abriu)."""
    if id_ == operador().id and not ativo:
        raise invalido("Você não pode desativar o próprio acesso.")
    o = _buscar_para_mexer(id_, "desativar o acesso")
    if o["ativo"] == ativo:
        return
    if not ativo and _ativos() <= 1:
        raise invalido("O Console precisa de pelo menos um operador ativo.")
    db().execute(text("update operadores set ativo = :a, sessao_versao = sessao_versao + 1, desafio = null where id = :i"),
                 {"a": ativo, "i": id_})
    auditoria.anotar("OPERADOR_REATIVADO" if ativo else "OPERADOR_DESATIVADO", _alvo(o))


def zerar_2fa(id_: int) -> None:
    """Perdeu o celular: no próximo login configura o app de novo. As sessões abertas dele caem."""
    o = _buscar_para_mexer(id_, "zerar a verificação em duas etapas")
    if id_ == operador().id and _ativos() <= 1:
        raise invalido("Você é o único operador ativo: não zere a sua própria verificação em duas etapas "
                       "(se perder o acesso, ninguém mais entra no Console).")
    db().execute(text("update operadores set totp_ativo = false, totp_segredo = null, totp_ultimo_passo = null, desafio = null, "
                      "sessao_versao = sessao_versao + 1 where id = :i"), {"i": id_})
    auditoria.anotar("OPERADOR_2FA_ZERADA", _alvo(o), "As sessões abertas foram encerradas")


def redefinir_senha(id_: int) -> str:
    """Gera uma senha provisória para outro operador (aparece só agora). As sessões dele caem e o
    Console exige a troca no próximo acesso."""
    if id_ == operador().id:
        raise invalido("Para a sua própria senha, use Minha conta > Trocar senha.")
    o = _buscar_para_mexer(id_, "redefinir a senha")
    p = seguranca.senha_provisoria()
    db().execute(text("update operadores set senha_hash = :h, trocar_senha = true, desafio = null, "
                      "sessao_versao = sessao_versao + 1 where id = :i"), {"h": seguranca.hash_senha(p), "i": id_})
    auditoria.anotar("OPERADOR_SENHA", _alvo(o), "As sessões abertas foram encerradas")
    return p


def trocar_senha(atual: str | None, nova: str | None) -> str:
    """Trocar a senha encerra as outras sessões do operador. Devolve o token novo desta."""
    id_ = operador().id
    chave = f"op-senha-atual:{id_}"
    if limite.bloqueado(chave):
        raise NegocioException(429, _MSG_TENTATIVAS)
    hash_ = db().execute(text("select senha_hash from operadores where id = :i"), {"i": id_}).scalar_one()
    if not seguranca.senha_confere(atual, hash_):
        limite.registrar_falha(chave)
        raise invalido("A senha atual não confere.")
    seguranca.validar_senha(nova)
    if seguranca.senha_confere(nova, hash_):
        raise invalido("A nova senha precisa ser diferente da atual.")
    limite.limpar_falhas(chave)
    versao = db().execute(text("update operadores set senha_hash = :h, trocar_senha = false, sessao_versao = sessao_versao + 1 "
                               "where id = :i returning sessao_versao"), {"h": seguranca.hash_senha(nova), "i": id_}).scalar_one()
    auditoria.anotar("SENHA_TROCADA", None, "As outras sessões foram encerradas")
    return seguranca.jwt_gerar_operador(id_, versao)
