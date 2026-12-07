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
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import operador
from vantia.nucleo.comum import agora
from vantia.nucleo.db import como_sistema, db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.seguranca import limite

log = logging.getLogger("vantia.console")

_MSG_TENTATIVAS = "Muitas tentativas. Espere 15 minutos."


def _exigir_2fa() -> bool:
    """VANTIA_CONSOLE_EXIGIR_2FA=false desliga a verificação em duas etapas do Console (entra só com a senha)."""
    return os.environ.get("VANTIA_CONSOLE_EXIGIR_2FA", "true").strip().lower() != "false"


def _entrada(token=None, desafio=None, configurar=None, segredo=None, qr_svg=None, trocar_senha=False) -> dict:
    return {"token": token, "desafio": desafio, "configurar": configurar, "segredo": segredo, "qrSvg": qr_svg,
            "trocarSenha": trocar_senha}


def _dto(o) -> dict:
    return {"id": o["id"], "nome": o["nome"], "email": o["email"], "ativo": o["ativo"], "doisFatores": o["totp_ativo"],
            "ultimoAcesso": o["ultimo_acesso"], "trocarSenha": o["trocar_senha"]}


def criar_iniciais() -> None:
    """Primeiro acesso ao Console: cada e-mail de VANTIA_PLATAFORMA_ADMINS vira operador (só se ainda não
    existir). A senha é a mesma do login dele no CRM, se tiver; senão VANTIA_CONSOLE_SENHA_INICIAL;
    senão uma provisória escrita no log uma única vez."""
    iniciais = [e.strip().lower() for e in config().plataforma_admins.split(",") if e.strip()]
    if not iniciais:
        return
    senha_inicial = os.environ.get("VANTIA_CONSOLE_SENHA_INICIAL", "")
    with como_sistema() as s:
        for email in iniciais:
            if s.execute(text("select count(*) from operadores where lower(email) = :e"), {"e": email}).scalar_one() > 0:
                continue
            u = s.execute(text("select nome, senha_hash from usuarios where lower(email) = :e"), {"e": email}).mappings().first()
            nome = email.split("@")[0] if u is None else u["nome"]
            trocar = False
            if u is not None:
                hash_ = u["senha_hash"]
            elif senha_inicial.strip():
                hash_ = seguranca.hash_senha(senha_inicial)
            else:
                p = seguranca.senha_provisoria()
                hash_ = seguranca.hash_senha(p)
                trocar = True
                log.warning("Console Vantia: operador %s criado com a senha provisória %s (troque no primeiro acesso).", email, p)
            s.execute(text("insert into operadores (nome, email, senha_hash, trocar_senha, criado_em) values (:n, :e, :h, :t, :a)"),
                      {"n": nome, "e": email, "h": hash_, "t": trocar, "a": agora()})


# ---------------------------------------------------------------- login


def entrar(email: str | None, senha: str | None) -> dict:
    e = "" if email is None else email.strip().lower()
    chave = "op:" + e
    if limite.bloqueado(chave):
        raise NegocioException(429, _MSG_TENTATIVAS)
    entrada = None
    with como_sistema() as s:
        o = s.execute(text("select * from operadores where lower(email) = :e"), {"e": e}).mappings().first()
        # Com e-mail inexistente confere contra um hash de mentira: a resposta demora o mesmo.
        ok = seguranca.senha_confere(senha, seguranca.HASH_FALSO if o is None else o["senha_hash"])
        if o is not None and ok and o["ativo"]:
            id_, trocar = o["id"], o["trocar_senha"]
            if not _exigir_2fa():
                # Desligado por configuração (VANTIA_CONSOLE_EXIGIR_2FA=false): entra só com a senha.
                s.execute(text("update operadores set ultimo_acesso = :a where id = :i"), {"a": agora(), "i": id_})
                entrada = _entrada(token=seguranca.jwt_gerar_operador(id_), trocar_senha=trocar)
            elif not o["totp_ativo"]:
                # Primeiro acesso: gera o segredo e só libera depois de confirmar um código.
                segredo = seguranca.totp_novo_segredo()
                s.execute(text("update operadores set totp_segredo = :s where id = :i"), {"s": seguranca.cifrar(segredo), "i": id_})
                entrada = _entrada(configurar=seguranca.jwt_gerar_etapa_operador(id_, "op-configurar"), segredo=segredo,
                                   qr_svg=qrcode.svg(seguranca.totp_uri(segredo, e, "Vantia Console")), trocar_senha=trocar)
            else:
                entrada = _entrada(desafio=seguranca.jwt_gerar_etapa_operador(id_, "op-2fa"), trocar_senha=trocar)
    if entrada is None:
        limite.registrar_falha(chave)
        raise NegocioException(401, "E-mail ou senha incorretos.")
    limite.limpar_falhas(chave)
    return entrada


def confirmar_codigo(desafio: str | None, codigo: str | None, configurando: bool) -> dict:
    try:
        id_ = seguranca.jwt_ler_etapa_operador(desafio or "", "op-configurar" if configurando else "op-2fa")
    except Exception:  # noqa: BLE001
        raise NegocioException(401, "O tempo acabou. Entre de novo.") from None
    chave = f"op2fa:{id_}"
    if limite.bloqueado(chave):
        raise NegocioException(429, _MSG_TENTATIVAS)
    confere = False
    with como_sistema() as s:
        o = s.execute(text("select * from operadores where id = :i"), {"i": id_}).mappings().first()
        if o is None or not o["ativo"]:
            raise NegocioException(401, "Acesso desativado.")
        if seguranca.totp_confere(seguranca.decifrar(o["totp_segredo"]), codigo):
            confere = True
            if configurando:
                s.execute(text("update operadores set totp_ativo = true where id = :i"), {"i": id_})
            s.execute(text("update operadores set ultimo_acesso = :a where id = :i"), {"a": agora(), "i": id_})
    if not confere:
        limite.registrar_falha(chave)
        raise NegocioException(401, "Código não confere.")
    limite.limpar_falhas(chave)
    return _entrada(token=seguranca.jwt_gerar_operador(id_), trocar_senha=o["trocar_senha"])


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
    return {"operador": _dto(o), "senhaProvisoria": p}


def ativar(id_: int, ativo: bool) -> None:
    if id_ == operador().id and not ativo:
        raise invalido("Você não pode desativar o próprio acesso.")
    if db().execute(text("update operadores set ativo = :a where id = :i"), {"a": ativo, "i": id_}).rowcount == 0:
        raise NegocioException.nao_encontrado("Operador")


def zerar_2fa(id_: int) -> None:
    """Perdeu o celular: no próximo login configura o app de novo."""
    if db().execute(text("update operadores set totp_ativo = false, totp_segredo = null where id = :i"), {"i": id_}).rowcount == 0:
        raise NegocioException.nao_encontrado("Operador")


def trocar_senha(atual: str | None, nova: str | None) -> None:
    id_ = operador().id
    hash_ = db().execute(text("select senha_hash from operadores where id = :i"), {"i": id_}).scalar_one()
    if not seguranca.senha_confere(atual, hash_):
        raise invalido("A senha atual não confere.")
    seguranca.validar_senha(nova)
    db().execute(text("update operadores set senha_hash = :h, trocar_senha = false where id = :i"),
                 {"h": seguranca.hash_senha(nova), "i": id_})
