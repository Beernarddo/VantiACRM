"""Chaves de API das integrações."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.usuario import Usuario


class ChaveApi(DaEmpresa, Base):
    """Chave de API para integrações (outro CRM, planilha automatizada, Zapier...). Cada chave
    pertence a uma empresa e só grava nela. Guardamos só o hash: a chave aparece uma vez.

    Construtor Java: ChaveApi(nome, prefixo, hash, criadoPor) ->
    `ChaveApi(nome=..., prefixo=..., hash=..., criado_por=...)`.
    """

    __tablename__ = "chaves_api"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    # Começo da chave (ex.: vtk_a1b2c3d4), para a pessoa reconhecer qual é.
    prefixo: Mapped[str] = mapped_column(String(16))
    # SHA-256 da chave inteira. A chave em si não fica guardada.
    hash: Mapped[str] = mapped_column(String(64))
    # A integração age em nome de quem criou a chave (precisa ser admin ativo).
    criado_por_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    ultimo_uso: Mapped[dt.datetime | None] = mapped_column(DateTime)
    revogada: Mapped[bool] = mapped_column(Boolean, default=False)

    criado_por: Mapped["Usuario"] = relationship(foreign_keys=[criado_por_id])
