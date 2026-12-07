"""Contrato: o que o cliente (organização) tem contratado."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.produto import Produto


class ContratoStatus(EnumTexto):
    ATIVO = "ATIVO"
    ENCERRADO = "ENCERRADO"  # chegou ao fim do prazo (ou foi substituído)
    CANCELADO = "CANCELADO"  # o cliente saiu antes do fim


class Contrato(DaEmpresa, Base):
    """Um produto contratado por um cliente: valor mensal, ativação, prazo e renovação.

    `produto` é o nome como veio (do outro CRM ou digitado); `produto_id` liga ao Portfólio quando o
    nome casa. O vencimento não é coluna: é data_inicio + prazo_meses (ver modulos/contrato/servico.py).
    """

    __tablename__ = "contratos"

    Status = ContratoStatus

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organizacao_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("organizacoes.id", ondelete="CASCADE"))
    numero: Mapped[str | None] = mapped_column(String(60))
    produto: Mapped[str] = mapped_column(String(160))
    produto_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("produtos.id", ondelete="SET NULL"))
    valor_mensal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    valor_instalacao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("1"))
    data_inicio: Mapped[dt.date | None] = mapped_column(Date)
    prazo_meses: Mapped[int | None] = mapped_column(Integer)
    renovacao_automatica: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[ContratoStatus] = coluna_enum(ContratoStatus, 12, default=ContratoStatus.ATIVO)
    data_fim: Mapped[dt.date | None] = mapped_column(Date)
    observacoes: Mapped[str | None] = mapped_column(String(2000))
    # Id do contrato no outro sistema (único por empresa quando preenchido).
    codigo_externo: Mapped[str | None] = mapped_column(String(80))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    organizacao: Mapped["Organizacao"] = relationship(foreign_keys=[organizacao_id])
    produto_ref: Mapped["Produto | None"] = relationship(foreign_keys=[produto_id])
