"""Contato: pessoa com quem a equipe fala."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import digitos_e_espacos, foi_alterado
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class Contato(DaEmpresa, Base):
    """Pessoa com quem a equipe fala. Pode estar ligada a uma organização.

    Construtor Java: Contato(nome) -> `Contato(nome=...)`.
    Ao gravar, `busca_telefones` recebe os dígitos de telefone e celular (separados por espaço) e, na
    alteração, `atualizado_em` é renovado (o @PrePersist/@PreUpdate do Java).
    """

    __tablename__ = "contatos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(160))
    telefone: Mapped[str | None] = mapped_column(String(30))
    cargo: Mapped[str | None] = mapped_column(String(80))
    observacoes: Mapped[str | None] = mapped_column(String(2000))
    departamento: Mapped[str | None] = mapped_column(String(80))
    celular: Mapped[str | None] = mapped_column(String(30))
    ramal: Mapped[str | None] = mapped_column(String(10))
    # Papéis do contato na empresa cliente (como no CRM que o Nexo lê).
    papel_legal: Mapped[bool] = mapped_column(Boolean, default=False)
    papel_cobranca: Mapped[bool] = mapped_column(Boolean, default=False)
    papel_autorizacao: Mapped[bool] = mapped_column(Boolean, default=False)
    papel_instalacao: Mapped[bool] = mapped_column(Boolean, default=False)
    # Só dígitos de telefone e celular, para a busca por número.
    busca_telefones: Mapped[str | None] = mapped_column(String(80))
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    responsavel_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    # Valores dos campos personalizados (JSON {"<id do campo>": valor}).
    extras: Mapped[str | None] = mapped_column(String(8000))
    # Id do contato no outro sistema: a importação atualiza em vez de duplicar.
    codigo_externo: Mapped[str | None] = mapped_column(String(80))

    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])
    responsavel: Mapped["Usuario | None"] = relationship(foreign_keys=[responsavel_id])

    def indexar_telefones(self) -> None:
        t = digitos_e_espacos((self.telefone or "") + " " + (self.celular or "")).strip()
        self.busca_telefones = t or None


@event.listens_for(Contato, "before_insert")
def _ao_criar(_mapper, _conexao, alvo: Contato):
    alvo.indexar_telefones()


@event.listens_for(Contato, "before_update")
def _ao_atualizar(_mapper, _conexao, alvo: Contato):
    if foi_alterado(alvo):
        alvo.atualizado_em = agora()
        alvo.indexar_telefones()
