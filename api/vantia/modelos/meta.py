"""Metas mensais por pessoa."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import BigInteger, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.db import Base, DaEmpresa


class Meta(DaEmpresa, Base):
    """Meta de uma pessoa num mês ("2026-12"): valor ganho (R$) e quantidade de vendas.

    Construtor Java: Meta(usuarioId, mes) -> `Meta(usuario_id=..., mes=...)`.
    No banco: única por (empresa_id, usuario_id, mes).
    """

    __tablename__ = "metas"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    mes: Mapped[str] = mapped_column(String(7))
    meta_valor: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    meta_quantidade: Mapped[int | None] = mapped_column(Integer)
