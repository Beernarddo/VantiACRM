"""Modelos de mensagem (textos prontos)."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import BigInteger, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class ModeloMensagemCanal(EnumTexto):
    WHATSAPP = "WHATSAPP"
    EMAIL = "EMAIL"


class ModeloMensagem(DaEmpresa, Base):
    """Texto pronto para WhatsApp ou e-mail, com variáveis como {primeiro_nome} e {empresa}.

    Construtor Java: ModeloMensagem(canal) -> `ModeloMensagem(canal=...)`.
    """

    __tablename__ = "modelos_mensagem"

    Canal = ModeloMensagemCanal

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    canal: Mapped[ModeloMensagemCanal] = coluna_enum(ModeloMensagemCanal, 10)
    nome: Mapped[str] = mapped_column(String(80))
    assunto: Mapped[str | None] = mapped_column(String(160))
    corpo: Mapped[str] = mapped_column(String(4000))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
