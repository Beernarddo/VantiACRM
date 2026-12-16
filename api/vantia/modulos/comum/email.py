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
from vantia.nucleo import rede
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


def _sem_quebra(s: str | None) -> str:
    """Cabeçalho de e-mail numa linha só (quebra de linha no assunto ou no nome viraria outro cabeçalho)."""
    return "" if s is None else " ".join(s.split())


def _montar(e: Email, s: Smtp) -> EmailMessage:
    m = EmailMessage()
    m["From"] = formataddr((_sem_quebra(e.nome_remetente) or "Vantia CRM", _sem_quebra(s.remetente)))
    m["To"] = _sem_quebra(e.para)
    if e.responder_para and e.responder_para.strip():
        m["Reply-To"] = _sem_quebra(e.responder_para)
    m["Subject"] = _sem_quebra(e.assunto)
    m.set_content(e.texto or "", charset="utf-8")
    return m


def enviar(e: Email, proprio: Smtp | None = None) -> str:
    """Envia pelo SMTP dado (o da empresa) ou, se None/vazio, pelo da Vantia. Devolve ENVIADO ou
    SIMULADO. Lança erro legível (502) se o servidor recusar.

    O SMTP da EMPRESA é um endereço escolhido pelo cliente: passa pela trava de saída
    (vantia/nucleo/rede.py: servidor público, portas de e-mail, conexão no IP conferido) e o erro que
    volta para a tela é genérico (o texto do servidor fica só no log)."""
    da_empresa = proprio is not None and proprio.configurado()
    s = proprio if da_empresa else _plataforma()
    if not s.configurado():
        with _trava:
            _simulados.appendleft(Simulado(e, agora()))
        # O corpo NUNCA vai para o log (pode levar link ou senha): só para quem e o assunto.
        log.info("E-mail SIMULADO (sem SMTP configurado) para %s: %s", e.para, e.assunto)
        return SIMULADO
    if da_empresa:
        return _enviar_pelo_da_empresa(e, s)
    try:
        m = _montar(e, s)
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


# Mensagens fixas (nada do que o servidor respondeu volta para a tela: o "Testar" não serve de sonda).
ERRO_CONEXAO = "Não foi possível enviar pelo servidor de e-mail da empresa. Confira servidor, porta e a opção de TLS."
ERRO_LOGIN = "O servidor de e-mail da empresa não aceitou o usuário e a senha."
ERRO_RECUSA = "O servidor de e-mail da empresa recusou a mensagem. Confira o remetente e o destinatário."


def _enviar_pelo_da_empresa(e: Email, s: Smtp) -> str:
    try:
        m = _montar(e, s)
        with rede.conectar_smtp(s.host, s.porta, tempo=10.0) as con:
            con.ehlo()
            if s.tls and not con.protegido:
                if con.has_extn("starttls"):
                    con.proteger()
                elif s.usuario and s.usuario.strip():
                    # Sem TLS a senha iria em claro (e quem está no caminho consegue tirar a oferta de TLS).
                    raise smtplib.SMTPNotSupportedError("servidor sem STARTTLS")
            if s.usuario and s.usuario.strip():
                con.login(s.usuario, s.senha or "")
            con.send_message(m)
        return ENVIADO
    except NegocioException as ex:
        # Endereço recusado pela trava (rede interna, porta fora da lista): a mensagem já é a nossa.
        raise NegocioException(502, ex.mensagem) from None
    except smtplib.SMTPAuthenticationError as ex:
        log.warning("SMTP da empresa recusou o login (para %s): %s", e.para, ex)
        raise NegocioException(502, ERRO_LOGIN) from None
    except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused, smtplib.SMTPDataError) as ex:
        log.warning("SMTP da empresa recusou a mensagem (para %s): %s", e.para, ex)
        raise NegocioException(502, ERRO_RECUSA) from None
    except Exception as ex:  # noqa: BLE001
        log.warning("Falha no SMTP da empresa (para %s): %s", e.para, ex)
        raise NegocioException(502, ERRO_CONEXAO) from None


def simulados() -> list[Simulado]:
    """Os últimos e-mails simulados, do mais novo para o mais antigo."""
    with _trava:
        return list(_simulados)


def _raiz(t: BaseException) -> str:
    while t.__cause__ is not None and t.__cause__ is not t:
        t = t.__cause__
    m = str(t)
    return type(t).__name__ if not m else m[:160]
