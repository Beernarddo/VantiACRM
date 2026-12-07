"""Etapas do funil de vendas."""
from __future__ import annotations

from sqlalchemy import BigInteger, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.db import Base, DaEmpresa


class Etapa(DaEmpresa, Base):
    """Etapa do funil, na ordem. Ganha/perdida não são etapas: são o status da oportunidade.

    Construtor Java: Etapa(nome, ordem, probabilidade) -> `Etapa(nome=..., ordem=..., probabilidade=...)`.
    """

    __tablename__ = "funil_etapas"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(60))
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    # Chance de fechar (0 a 100), usada na previsão ponderada do painel.
    probabilidade: Mapped[int] = mapped_column(Integer, default=0)
    # Playbook: objetivo e roteiro da etapa, mostrado na oportunidade.
    playbook: Mapped[str | None] = mapped_column(String(2000))
    # JSON com as chaves dos campos exigidos para entrar na etapa (ver RegrasEtapa).
    campos_obrigatorios: Mapped[str | None] = mapped_column(String(1000))
    # Dias sem atividade para a negociação "esfriar" nesta etapa. None = não avisa.
    dias_esfriar: Mapped[int | None] = mapped_column(Integer, default=7)
