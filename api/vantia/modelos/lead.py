"""Leads (interessados ainda não qualificados) e as regras da nota do lead."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import EnumTexto, coluna_enum, foi_alterado, so_digitos_ou_vazio
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class LeadStatus(EnumTexto):
    NOVO = "NOVO"
    EM_CONTATO = "EM_CONTATO"
    QUALIFICADO = "QUALIFICADO"
    CONVERTIDO = "CONVERTIDO"
    DESCARTADO = "DESCARTADO"


class Lead(DaEmpresa, Base):
    """Lead = interessado ainda não qualificado (mesmas colunas da tabela de leads que o Nexo puxa).
    Quando qualifica, vira oportunidade ("Gerar oportunidade") e fica CONVERTIDO.

    Construtor Java: Lead(razaoSocial, responsavel) -> `Lead(razao_social=..., responsavel=...)`.
    Ao gravar, `busca_telefone` recebe só os dígitos do telefone e, na alteração, `atualizado_em` é
    renovado (o @PrePersist/@PreUpdate do Java).
    """

    __tablename__ = "leads"

    Status = LeadStatus

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    # Id do registro no CRM de origem (integração). Único por empresa.
    codigo_externo: Mapped[str | None] = mapped_column(String(80))
    razao_social: Mapped[str] = mapped_column(String(160))
    cnpj: Mapped[str | None] = mapped_column(String(20))
    contato_nome: Mapped[str | None] = mapped_column(String(120))
    telefone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(160))
    interesse: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[LeadStatus] = coluna_enum(LeadStatus, 20, default=LeadStatus.NOVO)
    campanha: Mapped[str | None] = mapped_column(String(80))
    origem: Mapped[str | None] = mapped_column(String(60))
    observacoes: Mapped[str | None] = mapped_column(String(2000))
    # Vazio = lead sem responsável: fica na fila que a gestão distribui (vendedor não vê).
    responsavel_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    # Só o id (sem relacionamento, como no Java): a oportunidade gerada a partir deste lead.
    oportunidade_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    busca_telefone: Mapped[str | None] = mapped_column(String(40))
    # Valores dos campos personalizados (JSON {"<id do campo>": valor}).
    extras: Mapped[str | None] = mapped_column(String(8000))

    responsavel: Mapped["Usuario | None"] = relationship(foreign_keys=[responsavel_id])
    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])

    def indexar(self) -> None:
        self.busca_telefone = so_digitos_ou_vazio(self.telefone)


@event.listens_for(Lead, "before_insert")
def _ao_criar(_mapper, _conexao, alvo: Lead):
    alvo.indexar()


@event.listens_for(Lead, "before_update")
def _ao_atualizar(_mapper, _conexao, alvo: Lead):
    if foi_alterado(alvo):
        alvo.atualizado_em = agora()
        alvo.indexar()


class RegraPontuacaoOperador(EnumTexto):
    PREENCHIDO = "PREENCHIDO"
    IGUAL = "IGUAL"
    CONTEM = "CONTEM"


class RegraPontuacao(DaEmpresa, Base):
    """Regra da nota do lead: se o campo atende o operador, soma (ou tira) pontos.

    Construtor Java: RegraPontuacao(ordem, campo, operador, valor, pontos) -> os mesmos nomes.
    """

    __tablename__ = "lead_pontuacao_regras"

    Operador = RegraPontuacaoOperador

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    # ORIGEM, CAMPANHA, INTERESSE, CONTATO, TELEFONE, EMAIL, CNPJ ou c{id} (campo personalizado do lead).
    campo: Mapped[str] = mapped_column(String(40))
    operador: Mapped[RegraPontuacaoOperador] = coluna_enum(RegraPontuacaoOperador, 12)
    valor: Mapped[str | None] = mapped_column(String(120))
    pontos: Mapped[int] = mapped_column(Integer, default=0)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
