"""Motivos de perda."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class MotivoPerda(DaEmpresa, Base):
    """Motivo de perda da lista da empresa (Preço, Concorrente...). Usado no "Perdeu" e no relatório.

    Construtor Java: MotivoPerda(nome, ordem) -> `MotivoPerda(nome=..., ordem=...)`.
    """

    __tablename__ = "motivos_perda"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
