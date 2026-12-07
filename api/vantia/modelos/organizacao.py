"""Organização: a empresa para quem a equipe vende."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, Numeric, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import EnumTexto, coluna_enum, foi_alterado, so_digitos_ou_vazio
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.usuario import Usuario


class OrganizacaoSituacao(EnumTexto):
    PROSPECT = "PROSPECT"
    CLIENTE = "CLIENTE"
    INATIVO = "INATIVO"


class Organizacao(DaEmpresa, Base):
    """Empresa para quem a equipe vende (o "cliente do cliente").

    Construtor Java: Organizacao(nome) -> `Organizacao(nome=...)`.
    Ao gravar (inclusão e alteração), `busca_telefones` recebe só os dígitos do telefone e, na
    alteração, `atualizado_em` é renovado (o @PrePersist/@PreUpdate do Java).
    """

    __tablename__ = "organizacoes"

    Situacao = OrganizacaoSituacao

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    documento: Mapped[str | None] = mapped_column(String(20))
    telefone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(160))
    site: Mapped[str | None] = mapped_column(String(160))
    cidade: Mapped[str | None] = mapped_column(String(80))
    uf: Mapped[str | None] = mapped_column(String(2))
    observacoes: Mapped[str | None] = mapped_column(String(2000))
    nome_fantasia: Mapped[str | None] = mapped_column(String(160))
    situacao: Mapped[OrganizacaoSituacao] = coluna_enum(OrganizacaoSituacao, 20, default=OrganizacaoSituacao.PROSPECT)
    segmento: Mapped[str | None] = mapped_column(String(80))
    endereco: Mapped[str | None] = mapped_column(String(300))
    cliente_desde: Mapped[dt.date | None] = mapped_column(Date)
    # Pós-venda (mesmos campos do Nexo)
    farol: Mapped[str | None] = mapped_column(String(20))
    periodicidade: Mapped[str | None] = mapped_column(String(20))
    status_pos_venda: Mapped[str | None] = mapped_column(String(80))
    potencial: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    # No Java o campo se chamava "share".
    share_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    quantidade_pa: Mapped[int | None] = mapped_column(Integer)
    comentario_pos_venda: Mapped[str | None] = mapped_column(String(3000))
    # Data do relacionamento mais recente (mantida pelo serviço de relacionamento).
    ultimo_contato: Mapped[dt.date | None] = mapped_column(Date)
    # Só dígitos dos telefones, para achar por número com ou sem máscara.
    busca_telefones: Mapped[str | None] = mapped_column(String(80))
    # Empresa-mãe (matriz) desta, quando é filial. (Sem chave estrangeira no banco.)
    matriz_id: Mapped[int | None] = mapped_column(BigInteger)
    responsavel_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    # Valores dos campos personalizados (JSON {"<id do campo>": valor}).
    extras: Mapped[str | None] = mapped_column(String(8000))

    responsavel: Mapped["Usuario | None"] = relationship(foreign_keys=[responsavel_id])

    def indexar_telefone(self) -> None:
        self.busca_telefones = so_digitos_ou_vazio(self.telefone)


@event.listens_for(Organizacao, "before_insert")
def _ao_criar(_mapper, _conexao, alvo: Organizacao):
    alvo.indexar_telefone()


@event.listens_for(Organizacao, "before_update")
def _ao_atualizar(_mapper, _conexao, alvo: Organizacao):
    if foi_alterado(alvo):
        alvo.atualizado_em = agora()
        alvo.indexar_telefone()
