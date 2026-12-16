"""Cadastro de conta, login (com verificação em duas etapas) e "esqueci minha senha". São as
operações que rodam como SISTEMA (enxergando todas as empresas), porque ainda não se sabe de
qual empresa a pessoa é.

Sessão devolvida: {"token", "trocarSenha", "desafio"}. Quando a pessoa tem verificação em duas
etapas, o login devolve só o desafio, e o token sai em /entrar/2fa com o código do app.
"""
from __future__ import annotations

import datetime as dt
import logging
import os
import threading
from contextlib import contextmanager

from sqlalchemy import select, text

from vantia.config import config
from vantia.modelos import Empresa, Papel, Segmento, Usuario
from vantia.modulos.auditoria import servico as auditoria
from vantia.modulos.auth import dois_fatores
from vantia.modulos.comum import email as correio
from vantia.modulos.empresa import servico as empresas
from vantia.modulos.funil import servico as funil
from vantia.modulos.perda import servico as motivos_perda
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import grupo_do_ip, ip_atual, ip_publico
from vantia.nucleo.comum import agora, hoje
from vantia.nucleo.db import SISTEMA, como_sistema, db, empresa_atual
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.seguranca import limite

log = logging.getLogger("vantia.auth")

_MSG_BLOQUEADA = "Acesso desativado. Fale com o administrador da sua empresa."
_MSG_TENTATIVAS = "Muitas tentativas. Espere 15 minutos e tente de novo."
_MSG_LOGIN = "E-mail ou senha incorretos."
# Não afirma que o e-mail existe: é a mesma frase para qualquer cadastro que não pôde ser feito com ele.
_MSG_CADASTRO = ('Não foi possível criar a conta com este e-mail. Se você já tem uma conta, entre com ela '
                 'ou use "Esqueci minha senha".')

# Cadastro público: no máximo tantas tentativas por IP por hora (cada uma conta, dando certo ou não).
CADASTROS_POR_IP = 5
_UMA_HORA = 3600
# "Esqueci minha senha": por e-mail (5 em 15 min, para não encher a caixa de ninguém) e por IP.
_ESQUECI_POR_IP = 20


class _EmailEmUso(Exception):
    """O e-mail do cadastro já é de alguém. Leva só os textos (a transação é desfeita e o objeto se solta)."""

    def __init__(self, usuario: Usuario):
        self.email, self.nome = usuario.email, usuario.nome


def _chave_do_ip(fluxo: str) -> str | None:
    """Chave de limite por IP de quem chama, ou None quando o IP não é da internet (ver acesso.ip_publico)."""
    ip = ip_atual()
    return f"{fluxo}:ip:{grupo_do_ip(ip)}" if ip_publico(ip) else None


def _mostrar_links() -> bool:
    """VANTIA_DEV_MOSTRAR_LINKS=1: sem SMTP, o link de "esqueci minha senha" aparece no log e na lista
    de e-mails simulados. SÓ PARA DESENVOLVIMENTO LOCAL: é PROIBIDO em produção (quem lê o log assume
    qualquer conta), e por isso só vale quando VANTIA_URL_PUBLICA é localhost."""
    return os.environ.get("VANTIA_DEV_MOSTRAR_LINKS", "").strip() == "1" and seguranca._local(config().url_publica)


def _enviar_sem_derrubar(e: correio.Email) -> None:
    try:
        correio.enviar(e)
    except Exception:  # noqa: BLE001  aviso por e-mail nunca derruba a ação
        log.warning("Não enviou o e-mail \"%s\" para %s", e.assunto, seguranca.mascarar_email(e.para))


def _enviar_por_fora(e: correio.Email) -> None:
    """Com SMTP de verdade, envia numa thread: a resposta não espera o servidor de e-mail (e o tempo
    da resposta não conta se o e-mail existe). Simulado, é imediato."""
    if correio.plataforma_configurada():
        threading.Thread(target=_enviar_sem_derrubar, args=(e,), daemon=True).start()
    else:
        _enviar_sem_derrubar(e)


@contextmanager
def _sistema():
    """Transação como SISTEMA: a corrente, se já for (Console), ou uma própria."""
    if empresa_atual() == SISTEMA:
        yield db()
    else:
        with como_sistema() as s:
            yield s


def _sessao(token: str | None, trocar_senha: bool, desafio: str | None = None) -> dict:
    return {"token": token, "trocarSenha": trocar_senha, "desafio": desafio}


def _por_email(email_norm: str | None) -> Usuario | None:
    return db().execute(select(Usuario).where(Usuario.email == email_norm)).scalars().first()


# ---------------------------------------------------------------- cadastro


def cadastrar(nome_empresa: str, nome: str, email: str, senha: str, segmento: str | None = None) -> dict:
    """segmento = modelo de partida (Segmento); vazio = Assinatura, o desenho original."""
    seguranca.validar_senha(senha)
    # Cadastro é aberto na internet: cada IP cria poucas contas por hora (conta toda tentativa).
    do_ip = _chave_do_ip("cadastro")
    if do_ip is not None:
        if limite.bloqueado(do_ip, CADASTROS_POR_IP, _UMA_HORA):
            raise NegocioException(429, "Muitas contas criadas a partir deste endereço. Tente de novo em uma hora.")
        limite.registrar_falha(do_ip, _UMA_HORA)
    dias = config().teste_dias
    ate = hoje() + dt.timedelta(days=dias)
    try:
        with _sistema() as s:
            admin = _criar_empresa_com_admin(nome_empresa, nome, email, seguranca.hash_senha(senha), False, segmento,
                                             publico=True)
            # Conta criada pelo site entra no plano de cadastro (padrão: Completo) em teste grátis
            # por tantos dias (0 = sem teste).
            s.execute(text("update empresas set plano_id = (select id from planos where nome = :p) where id = :i"),
                      {"p": config().plano_cadastro, "i": admin.empresa_id})
            if dias > 0:
                s.execute(text("update empresas set teste_ate = :d where id = :i"), {"d": ate, "i": admin.empresa_id})
            else:
                s.execute(text("update empresas set pago_desde = :d where id = :i"), {"d": hoje(), "i": admin.empresa_id})
    except _EmailEmUso as e:
        # Não cria nada e não confirma na tela que o e-mail é de um cliente: quem é dono do e-mail
        # fica sabendo por e-mail (no máximo um aviso por hora).
        _avisar_dono_do_email(e.email, e.nome)
        raise conflito(_MSG_CADASTRO) from None
    auditoria.registrar(admin.empresa_id, admin.id, admin.nome, "CONTA_CRIADA",
                        f"Cadastro pelo site, em teste grátis até {ate:%d/%m/%Y}" if dias > 0 else "Cadastro pelo site")
    return _sessao(seguranca.jwt_gerar(admin.id, admin.empresa_id, admin.sessao_versao or 0), False)


def _avisar_dono_do_email(email: str, nome: str) -> None:
    chave = f"aviso-cadastro:{email}"
    if limite.bloqueado(chave, 1, _UMA_HORA):
        return
    limite.registrar_falha(chave, _UMA_HORA)
    url = config().url_publica.rstrip("/")
    _enviar_por_fora(correio.Email(
        email, "Vantia CRM: você já tem uma conta",
        f"Olá, {nome.split(' ')[0]}.\n\nAlguém tentou criar uma conta nova no Vantia CRM com este e-mail, "
        "mas ele já tem acesso ao sistema. Nada foi alterado.\n\n"
        f"Se foi você, entre em {url} com a sua senha (ou use \"Esqueci minha senha\").\n"
        "Se não foi você, pode ignorar este e-mail.", None, "Vantia CRM"))


def criar_conta_cliente(nome_empresa: str, nome: str, email: str, segmento: str | None, plano_id: int | None) -> dict:
    """A Vantia cria a conta do cliente (Console): admin com senha provisória.
    Devolve {empresaId, usuarioId, email, senhaProvisoria}."""
    provisoria = seguranca.senha_provisoria()
    with _sistema() as s:
        admin = _criar_empresa_com_admin(nome_empresa, nome, email, seguranca.hash_senha(provisoria), True, segmento)
        s.execute(text("update empresas set plano_id = :p where id = :i"), {"p": plano_id, "i": admin.empresa_id})
    return {"empresaId": admin.empresa_id, "usuarioId": admin.id, "email": admin.email, "senhaProvisoria": provisoria}


def _criar_empresa_com_admin(nome_empresa: str, nome: str, email: str, hash_: str, provisoria: bool,
                             segmento: str | None, publico: bool = False) -> Usuario:
    """Precisa de uma transação como SISTEMA aberta. `publico`: veio do cadastro aberto (e-mail em uso
    não é dito na resposta); pelo Console, o operador vê a mensagem direta."""
    seg = Segmento.de(segmento)
    if seg is None:
        raise invalido("Tipo de negócio inválido.")
    email_norm = Usuario.normalizar_email(email)
    existente = _por_email(email_norm)
    if existente is not None:
        if publico:
            raise _EmailEmUso(existente)
        raise conflito("Este e-mail já tem uma conta. Entre com ele.")
    empresa = Empresa(nome=nome_empresa.strip())
    empresas.aplicar(empresa, seg)
    db().add(empresa)
    db().flush()
    admin = Usuario(nome=nome.strip(), email=email_norm, senha_hash=hash_, papel=Papel.ADMIN, empresa_id=empresa.id,
                    trocar_senha=provisoria, ultimo_acesso=None if provisoria else agora())
    db().add(admin)
    db().flush()
    funil.criar_padrao(empresa.id, seg.etapas)
    motivos_perda.criar_padrao(empresa.id, seg.motivos_perda)
    return admin


# ---------------------------------------------------------------- login


def entrar(email: str, senha: str) -> dict:
    """Por fora, toda recusa é igual (401 "E-mail ou senha incorretos."): e-mail que não existe, senha
    errada, conta suspensa ou pessoa desativada. Assim a resposta não confirma que uma senha vazada
    está certa. O motivo de verdade vai para a auditoria e, por e-mail, para o dono do e-mail."""
    email_norm = Usuario.normalizar_email(email)
    ip = ip_atual()
    if limite.tentativa_bloqueada("login", email_norm, ip):
        raise NegocioException(429, _MSG_TENTATIVAS)
    sessao, quem, impedimento, avisar = None, None, None, None
    with _sistema():
        u = _por_email(email_norm)
        # Com e-mail inexistente confere contra um hash de mentira: a resposta demora o mesmo.
        senha_ok = seguranca.senha_confere(senha, u.senha_hash if u is not None else seguranca.HASH_FALSO)
        if u is not None:
            quem = (u.empresa_id, u.id, u.nome)
            if senha_ok:
                impedimento = _impedimento(u)
                if impedimento is not None:
                    avisar = (u.email, u.nome, impedimento)
                else:
                    if seguranca.hash_fraco(u.senha_hash):
                        u.senha_hash = seguranca.hash_senha(senha)  # refaz com o custo atual do BCrypt
                    if u.totp_ativo:
                        # Desafio de uso único: o banco guarda só o último emitido.
                        jti = seguranca.aleatorio(16)
                        u.desafio_2fa = seguranca.sha256_hex(jti)
                        sessao = _sessao(None, False, seguranca.jwt_gerar_desafio(u.id, jti))
                    else:
                        u.ultimo_acesso = agora()
                        sessao = _sessao(seguranca.jwt_gerar(u.id, u.empresa_id, u.sessao_versao or 0), u.trocar_senha)
    if sessao is None:
        limite.tentativa_falhou("login", email_norm, ip)
        if quem is not None:
            if impedimento is None:
                auditoria.registrar(*quem, "LOGIN_FALHOU", None)
            else:
                auditoria.registrar(*quem, "LOGIN_RECUSADO", "Senha certa, mas: " + impedimento)
        if avisar is not None:
            _avisar_acesso_recusado(*avisar)
        raise NegocioException(401, _MSG_LOGIN)
    limite.tentativa_ok("login", email_norm, ip)
    if sessao["token"] is not None:
        auditoria.registrar(*quem, "LOGIN", None)
    return sessao


def entrar_com_codigo(desafio: str, codigo: str) -> dict:
    """Segundo passo: o código do app autenticador (ou um código de recuperação). O desafio vale uma
    vez (e só o último emitido) e o mesmo código do app não é aceito duas vezes."""
    try:
        usuario_id, jti = seguranca.jwt_ler_desafio(desafio)
    except Exception:  # noqa: BLE001
        raise NegocioException(401, "O tempo para digitar o código acabou. Entre de novo.") from None
    # Por pessoa (quem chega aqui já acertou a senha) e também por IP.
    chave, do_ip = f"2fa:{usuario_id}", _chave_do_ip("2fa")
    if limite.bloqueado(chave) or (do_ip is not None and limite.bloqueado(do_ip, limite.MAXIMO_POR_IP)):
        raise NegocioException(429, _MSG_TENTATIVAS)
    sessao, quem = None, None
    with _sistema() as s:
        u = s.get(Usuario, usuario_id)
        if u is not None and _impedimento(u) is None and u.desafio_2fa == seguranca.sha256_hex(jti):
            quem = (u.empresa_id, u.id, u.nome)
            if dois_fatores.confere(u, codigo):
                u.desafio_2fa = None
                u.ultimo_acesso = agora()
                sessao = _sessao(seguranca.jwt_gerar(u.id, u.empresa_id, u.sessao_versao or 0), u.trocar_senha)
    if quem is None:
        raise NegocioException(401, "O tempo para digitar o código acabou. Entre de novo.")
    if sessao is None:
        limite.registrar_falha(chave)
        if do_ip is not None:
            limite.registrar_falha(do_ip)
        auditoria.registrar(*quem, "LOGIN_2FA_FALHOU", None)
        raise NegocioException(401, "Código não confere.")
    limite.limpar_falhas(chave)
    auditoria.registrar(*quem, "LOGIN", "Com verificação em duas etapas")
    return sessao


def _impedimento(u: Usuario) -> str | None:
    """Por que esta pessoa não entra mesmo com a senha certa (None = pode entrar)."""
    e = db().get(Empresa, u.empresa_id)
    if e is None or not e.ativa:
        return (f"Conta suspensa: {e.bloqueio_motivo}. Fale com a Vantia Tech."
                if e is not None and e.bloqueio_motivo is not None else _MSG_BLOQUEADA)
    if not u.ativo:
        return _MSG_BLOQUEADA
    return None


def _exigir_ativo(u: Usuario) -> None:
    motivo = _impedimento(u)
    if motivo is not None:
        raise NegocioException(403, motivo)


def _avisar_acesso_recusado(email: str, nome: str, motivo: str) -> None:
    """A tela de login não diz o motivo (ver `entrar`): quem acertou a senha recebe por e-mail, no
    máximo uma vez por hora."""
    chave = f"aviso-recusa:{email}"
    if limite.bloqueado(chave, 1, _UMA_HORA):
        return
    limite.registrar_falha(chave, _UMA_HORA)
    _enviar_por_fora(correio.Email(
        email, "Vantia CRM: não foi possível entrar",
        f"Olá, {nome.split(' ')[0]}.\n\nVocê tentou entrar no Vantia CRM e a senha estava certa, mas o acesso está "
        f"bloqueado:\n\n{motivo}\n\nSe não foi você quem tentou entrar, troque a sua senha assim que o acesso voltar.",
        None, "Vantia CRM"))


# ---------------------------------------------------------------- esqueci minha senha


def esqueci_senha(email_informado: str | None) -> None:
    """Sempre responde igual (não revela se o e-mail existe). O link vale 1 hora e uma vez."""
    email_norm = Usuario.normalizar_email(email_informado)
    if not email_norm:
        return
    chave, do_ip = f"esqueci:{email_norm}", _chave_do_ip("esqueci")
    if limite.bloqueado(chave) or (do_ip is not None and limite.bloqueado(do_ip, _ESQUECI_POR_IP)):
        return
    limite.registrar_falha(chave)  # no máximo 5 links a cada 15 minutos por e-mail
    if do_ip is not None:
        limite.registrar_falha(do_ip)  # e 20 pedidos por IP (não dá para disparar e-mail para uma lista)
    token = seguranca.aleatorio(32)
    with _sistema() as s:
        u = _por_email(email_norm)
        if u is None or not u.ativo:
            return
        e = s.get(Empresa, u.empresa_id)
        if e is None or not e.ativa:
            return
        s.execute(text("update senha_tokens set usado_em = :a where usuario_id = :u and usado_em is null"),
                  {"a": agora(), "u": u.id})
        s.execute(text("insert into senha_tokens (usuario_id, hash, expira_em, criado_em) values (:u, :h, :x, :a)"),
                  {"u": u.id, "h": seguranca.sha256_hex(token), "x": agora() + dt.timedelta(hours=1), "a": agora()})
    auditoria.registrar(u.empresa_id, u.id, u.nome, "SENHA_ESQUECIDA", None)
    link = config().url_publica.rstrip("/") + "/#/redefinir/" + token
    mensagem = correio.Email(
        u.email, "Vantia CRM: crie uma nova senha",
        f"Olá, {u.nome.split(' ')[0]}.\n\nRecebemos um pedido para trocar a senha da sua conta no Vantia CRM.\n"
        f"Para criar uma nova senha, abra o link abaixo (vale por 1 hora):\n\n{link}"
        "\n\nSe não foi você, ignore este e-mail: sua senha continua a mesma.", None, "Vantia CRM")
    quem = seguranca.mascarar_email(u.email)
    if correio.plataforma_configurada():
        log.info("Pedido de nova senha para %s: link enviado por e-mail.", quem)
        _enviar_por_fora(mensagem)
    elif _mostrar_links():
        # Só desenvolvimento local (ver _mostrar_links): o link fica à vista.
        log.warning("VANTIA_DEV_MOSTRAR_LINKS=1 (PROIBIDO em produção). Link de nova senha de %s: %s", quem, link)
        _enviar_sem_derrubar(mensagem)  # sem SMTP vira e-mail simulado (lista em memória)
    else:
        # Sem SMTP o link NÃO é escrito em lugar nenhum: quem lê o log não pode assumir a conta.
        log.warning("Pedido de nova senha para %s, mas não há SMTP configurado (VANTIA_SMTP_HOST): o e-mail NÃO foi "
                    "enviado e o link não é registrado. O administrador da empresa pode gerar uma senha provisória.", quem)


def redefinir_senha(token: str | None, nova: str) -> None:
    """Trocar a senha pelo link derruba as sessões abertas da pessoa (versão de sessão)."""
    seguranca.validar_senha(nova)
    with _sistema() as s:
        usuario_id = s.execute(text(
            "select usuario_id from senha_tokens where hash = :h and usado_em is null and expira_em > :a"),
            {"h": seguranca.sha256_hex(token or ""), "a": agora()}).scalars().first()
        if usuario_id is None:
            raise invalido('Este link já foi usado ou venceu. Peça um novo em "Esqueci minha senha".')
        u = s.get(Usuario, usuario_id)
        if u is None:
            raise NegocioException.nao_encontrado("Usuário")
        _exigir_ativo(u)
        u.senha_hash = seguranca.hash_senha(nova)
        u.trocar_senha = False
        u.desafio_2fa = None
        u.encerrar_sessoes()
        s.execute(text("update senha_tokens set usado_em = :a where usuario_id = :u and usado_em is null"),
                  {"a": agora(), "u": usuario_id})
    # Destrava só as tentativas deste IP (quem redefiniu); bloqueios de outros IPs continuam.
    limite.tentativa_ok("login", u.email, ip_atual())
    auditoria.registrar(u.empresa_id, u.id, u.nome, "SENHA_REDEFINIDA", "As sessões abertas foram encerradas")


# ---------------------------------------------------------------- suporte da Vantia


def entrar_como_suporte(empresa_id: int, operador_id: int, operador_nome: str) -> dict:
    """Token de 1 hora como o administrador mais antigo da empresa, marcado como suporte.

    O que a sessão de suporte NÃO faz está nas rotas (`sem_suporte=`): usuários, senhas, 2FA, chaves
    de API, webhooks e conexões são do administrador do cliente. Cada abertura fica na auditoria da
    empresa (que o administrador vê em Configurações > Auditoria), aparece no sino dos
    administradores e vai por e-mail para eles.
    """
    with _sistema() as s:
        e = s.get(Empresa, empresa_id)
        if e is None:
            raise NegocioException.nao_encontrado("Conta")
        op = s.execute(text("select sessao_versao from operadores where id = :i and ativo = true"),
                       {"i": operador_id}).mappings().first()
        if op is None:
            raise NegocioException(403, "Só um operador ativo do Console abre sessão de suporte.")
        admins = list(s.execute(select(Usuario).where(
            Usuario.empresa_id == empresa_id, Usuario.ativo.is_(True), Usuario.papel == Papel.ADMIN)
            .order_by(Usuario.id)).scalars())
        if not admins:
            raise conflito("Esta conta não tem administrador ativo.")
        admin = admins[0]
        nome_empresa, avisar = e.nome, [(a.email, a.nome) for a in admins]
    auditoria.registrar(empresa_id, None, f"{operador_nome} (Vantia Tech)", "VANTIA_ACESSO",
                        f"Entrou como {admin.nome} para suporte")
    quando = agora()
    for email, nome in avisar:
        _enviar_por_fora(correio.Email(
            email, "Vantia CRM: o suporte da Vantia acessou a sua conta",
            f"Olá, {nome.split(' ')[0]}.\n\n{operador_nome}, da equipe de suporte da Vantia Tech, abriu uma sessão de suporte "
            f"na conta {nome_empresa} em {quando:%d/%m/%Y às %H:%M}. A sessão dura até 1 hora.\n\n"
            "O suporte não cria usuários, não troca senhas e não gera chaves de API. Tudo o que foi feito fica em "
            "Configurações > Auditoria, marcado como \"suporte Vantia\".\n\n"
            "Se você não pediu suporte, fale com a Vantia Tech.", None, "Vantia CRM"))
    return _sessao(seguranca.jwt_gerar_suporte(admin.id, empresa_id, operador_id, operador_nome, op["sessao_versao"]), False)
