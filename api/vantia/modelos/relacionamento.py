"""Histórico de relacionamento com o cliente e o registro de "quem mudou o quê" no pós-venda."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.contato import Contato
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class Relacionamento(DaEmpresa, Base):
    """Um contato feito com o cliente (o "Registrar contato" do Nexo): quando, como, por quê e o quê.

    Construtor Java: Relacionamento(organizacao, usuario) -> `Relacionamento(organizacao=..., usuario=...)`.
    """

    __tablename__ = "relacionamentos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organizacao_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    contato_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("contatos.id"))
    data: Mapped[dt.date] = mapped_column(Date)
    tipo: Mapped[str] = mapped_column(String(20))
    motivo: Mapped[str | None] = mapped_column(String(80))
    descricao: Mapped[str | None] = mapped_column(String(2000))
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    editado_em: Mapped[dt.datetime | None] = mapped_column(DateTime)

    organizacao: Mapped["Organizacao"] = relationship(foreign_keys=[organizacao_id])
    contato: Mapped["Contato | None"] = relationship(foreign_keys=[contato_id])
    usuario: Mapped["Usuario"] = relationship(foreign_keys=[usuario_id])


class OrganizacaoAlteracao(DaEmpresa, Base):
    """ "Quem mudou o quê" no pós-venda do cliente: campo, antes, depois, quem e quando. Só cresce.

    Construtor Java: OrganizacaoAlteracao(organizacao, campo, antes, depois, usuario) -> os mesmos nomes.
    """

    __tablename__ = "organizacao_alteracoes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organizacao_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    campo: Mapped[str] = mapped_column(String(30))
    antes: Mapped[str | None] = mapped_column(String(3000))
    depois: Mapped[str | None] = mapped_column(String(3000))
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    organizacao: Mapped["Organizacao"] = relationship(foreign_keys=[organizacao_id])
    usuario: Mapped["Usuario"] = relationship(foreign_keys=[usuario_id])
