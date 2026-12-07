"""Catálogo de produtos (Portfólio), itens da proposta e tabelas de preço livres."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import foi_alterado
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.oportunidade import Oportunidade
    from vantia.modelos.usuario import Usuario


class Produto(DaEmpresa, Base):
    """Item do catálogo (Portfólio): o que a empresa vende, com preço de tabela.

    Construtor Java: Produto(nome) -> `Produto(nome=...)`.
    """

    __tablename__ = "produtos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    codigo: Mapped[str | None] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(String(1000))
    preco_mensal: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    preco_instalacao: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    unidade: Mapped[str | None] = mapped_column(String(20))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)


class ItemOportunidade(DaEmpresa, Base):
    """Linha da proposta de uma oportunidade (produto do catálogo ou item avulso).

    Construtor Java: ItemOportunidade(oportunidade, produto, descricao, quantidade, precoMensal,
    precoInstalacao, descontoPct, ordem) -> os mesmos nomes em snake_case.
    """

    __tablename__ = "oportunidade_itens"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    oportunidade_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    produto_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("produtos.id"))
    descricao: Mapped[str] = mapped_column(String(160))
    quantidade: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    preco_mensal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    preco_instalacao: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    desconto_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    ordem: Mapped[int] = mapped_column(Integer, default=0)

    oportunidade: Mapped["Oportunidade"] = relationship(foreign_keys=[oportunidade_id])
    produto: Mapped["Produto | None"] = relationship(foreign_keys=[produto_id])


class TabelaPreco(DaEmpresa, Base):
    """Tabela de preço livre: colunas e linhas definidas pela empresa (guardadas em JSON).

    Construtor Java: TabelaPreco(nome) -> `TabelaPreco(nome=...)`.
    ATENÇÃO ao nome: a coluna da chave estrangeira no banco se chama "atualizado_por" (sem _id) e o
    relacionamento Java também (atualizadoPor). Aqui o relacionamento fica com o nome `atualizado_por`
    (o usuário) e a coluna com o atributo `atualizado_por_id` (o id).
    """

    __tablename__ = "tabelas_preco"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str | None] = mapped_column(String(1000))
    colunas: Mapped[str] = mapped_column(String(8000))
    linhas: Mapped[str] = mapped_column(String(1000000))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    atualizado_por_id: Mapped[int | None] = mapped_column("atualizado_por", BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    atualizado_por: Mapped["Usuario | None"] = relationship(foreign_keys=[atualizado_por_id])


@event.listens_for(TabelaPreco, "before_update")
def _ao_atualizar(_mapper, _conexao, alvo: TabelaPreco):
    if foi_alterado(alvo):
        alvo.atualizado_em = agora()
