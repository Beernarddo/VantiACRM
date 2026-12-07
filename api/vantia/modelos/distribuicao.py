"""Rodízio de leads."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class RegraDistribuicaoCampo(EnumTexto):
    ORIGEM = "ORIGEM"
    CAMPANHA = "CAMPANHA"
    INTERESSE = "INTERESSE"


class RegraDistribuicao(DaEmpresa, Base):
    """Regra do rodízio de leads: se o lead bate no campo/valor (vazio = qualquer lead), vai para o
    próximo da fila de usuários. A fila anda a partir do último que recebeu.

    Construtor Java: RegraDistribuicao(ordem) -> `RegraDistribuicao(ordem=...)`.
    """

    __tablename__ = "distribuicao_regras"

    Campo = RegraDistribuicaoCampo

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    campo: Mapped[RegraDistribuicaoCampo | None] = coluna_enum(RegraDistribuicaoCampo, 12)
    valor: Mapped[str | None] = mapped_column(String(80))
    # JSON com os ids dos usuários da fila, na ordem.
    usuarios: Mapped[str] = mapped_column(String(2000))
    ultimo_usuario_id: Mapped[int | None] = mapped_column(BigInteger)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
