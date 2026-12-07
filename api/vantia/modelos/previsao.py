"""Previsão de vendas: ajuste do gestor."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import BigInteger, DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class AjustePrevisao(DaEmpresa, Base):
    """O número que o gestor acredita para um vendedor num mês (substitui o calculado).

    Construtor Java: AjustePrevisao(mes, usuarioId) -> `AjustePrevisao(mes=..., usuario_id=...)`;
    em seguida chame `ajustar(valor, observacao, por)` (valor e ajustado_por_id são obrigatórios no banco).
    No banco: único por (empresa_id, mes, usuario_id). Só ids, sem chave estrangeira.
    """

    __tablename__ = "previsao_ajustes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    mes: Mapped[str] = mapped_column(String(7))
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2))
    observacao: Mapped[str | None] = mapped_column(String(300))
    ajustado_por_id: Mapped[int] = mapped_column(BigInteger)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    def ajustar(self, valor: Decimal, observacao: str | None, por: int) -> None:
        self.valor = valor
        self.observacao = observacao
        self.ajustado_por_id = por
        self.atualizado_em = agora()
