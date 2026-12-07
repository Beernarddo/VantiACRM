"""Faturamento: quanto o cliente (organização) pagou em cada mês."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class Faturamento(DaEmpresa, Base):
    """O valor faturado de um cliente num mês, aberto por contrato quando a origem informa.

    `mes` é sempre o dia 1. `contrato_id` vazio = faturamento do cliente sem contrato. Único por
    (cliente, contrato, mês): lançar de novo substitui o valor, não soma (ver modulos/faturamento/servico.py).
    """

    __tablename__ = "faturamentos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organizacao_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("organizacoes.id", ondelete="CASCADE"))
    contrato_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("contratos.id", ondelete="SET NULL"))
    mes: Mapped[dt.date] = mapped_column(Date)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    # De onde veio o número ("manual", nome do sistema de origem).
    origem: Mapped[str | None] = mapped_column(String(60))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
