"""Envio de e-mail. Por padrão usa o SMTP da Vantia (VANTIA_SMTP_*); a empresa pode ter o próprio
SMTP (Configurações › Canais). Sem SMTP nenhum, o e-mail é "simulado": vai para o log e para a
lista `simulados()` (útil em desenvolvimento e nos testes), e quem chamou fica sabendo.
"""
from __future__ import annotations

import datetime as dt
import logging
import smtplib
import threading
from collections import deque
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

from vantia.config import config
from vantia.nucleo.comum import agora
from vantia.nucleo.erros import NegocioException

log = logging.getLogger("vantia.email")

ENVIADO = "ENVIADO"
SIMULADO = "SIMULADO"


@dataclass(frozen=True)
class Smtp:
    """Servidor SMTP. senha em texto (já decifrada)."""

    host: str | None
    porta: int = 587
    usuario: str | None = None
    senha: str | None = None
    remetente: str | None = None
    tls: bool = True

    def configurado(self) -> bool:
        return self.host is not None and bool(self.host.strip())


@dataclass(frozen=True)
class Email:
    para: str
    assunto: str | None
    texto: str | None
    responder_para: str | None = None
    nome_remetente: str | None = None


@dataclass(frozen=True)
class Simulado:
    email: Email
    em: dt.datetime


_simulados: deque[Simulado] = deque(maxlen=50)
_trava = threading.Lock()


def _plataforma() -> Smtp:
    c = config()
    return Smtp(c.smtp_host, c.smtp_port, c.smtp_user, c.smtp_pass, c.email_remetente, True)


def plataforma_configurada() -> bool:
    return _plataforma().configurado()


def enviar(e: Email, proprio: Smtp | None = None) -> str:
    """Envia pelo SMTP dado (o da empresa) ou, se None/vazio, pelo da Vantia. Devolve ENVIADO ou
    SIMULADO. Lança erro legível (502) se o servidor recusar."""
    s = proprio if proprio is not None and proprio.configurado() else _plataforma()
    if not s.configurado():
        with _trava:
            _simulados.appendleft(Simulado(e, agora()))
        log.info("E-mail SIMULADO (sem SMTP configurado) para %s: %s\n%s", e.para, e.assunto, e.texto)
        return SIMULADO
    try:
        m = EmailMessage()
        m["From"] = formataddr((e.nome_remetente or "Vantia CRM", s.remetente or ""))
        m["To"] = e.para
        if e.responder_para and e.responder_para.strip():
            m["Reply-To"] = e.responder_para
        m["Subject"] = e.assunto or ""
        m.set_content(e.texto or "", charset="utf-8")
        with smtplib.SMTP(s.host, s.porta, timeout=15) as con:
            con.ehlo()
            # Como o "starttls.enable" do JavaMail: usa TLS quando o servidor oferece.
            if s.tls and con.has_extn("starttls"):
                con.starttls()
                con.ehlo()
            if s.usuario and s.usuario.strip():
                con.login(s.usuario, s.senha or "")
            con.send_message(m)
        return ENVIADO
    except Exception as ex:  # noqa: BLE001
        log.warning("Falha ao enviar e-mail para %s: %s", e.para, ex)
        raise NegocioException(502, "O servidor de e-mail recusou o envio: " + _raiz(ex)) from ex


def simulados() -> list[Simulado]:
    """Os últimos e-mails simulados, do mais novo para o mais antigo."""
    with _trava:
        return list(_simulados)


def _raiz(t: BaseException) -> str:
    while t.__cause__ is not None and t.__cause__ is not t:
        t = t.__cause__
    m = str(t)
    return type(t).__name__ if not m else m[:160]
