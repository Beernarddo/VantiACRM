"""Oportunidades (negociações do funil), sua linha do tempo e os eventos da inspeção do pipeline."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, Numeric, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from vantia.modelos._base import EnumTexto, coluna_enum, cortar, foi_alterado
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.contato import Contato
    from vantia.modelos.funil import Etapa
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class OportunidadeStatus(EnumTexto):
    ABERTA = "ABERTA"
    GANHA = "GANHA"
    PERDIDA = "PERDIDA"


class OportunidadeCategoria(EnumTexto):
    """Categoria da previsão de vendas (vazio = PIPELINE)."""

    PIPELINE = "PIPELINE"
    MELHOR_CASO = "MELHOR_CASO"
    COMPROMISSO = "COMPROMISSO"
    OMITIDA = "OMITIDA"


class OportunidadeAprovacao(EnumTexto):
    """Aprovação de desconto da proposta."""

    PENDENTE = "PENDENTE"
    APROVADA = "APROVADA"
    RECUSADA = "RECUSADA"


class Oportunidade(DaEmpresa, Base):
    """Negociação no funil.

    Construtor Java: Oportunidade(titulo, etapa, responsavel) -> `Oportunidade(titulo=..., etapa=..., responsavel=...)`.
    - Trocar a etapa (`etapa` ou `etapa_id`) renova `etapa_desde` (o setEtapa do Java).
    - `atualizado_em` é renovado a cada alteração gravada (@PreUpdate).
    - `categoria` devolve PIPELINE quando `categoria_previsao` está vazia (o getCategoria do Java).
    - No Java, `aprovacao_status` era o campo "aprovacao" e `categoria_previsao` o campo "categoria".
    """

    __tablename__ = "oportunidades"

    Status = OportunidadeStatus
    Categoria = OportunidadeCategoria
    Aprovacao = OportunidadeAprovacao

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    titulo: Mapped[str] = mapped_column(String(160))
    valor: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0"))
    etapa_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("funil_etapas.id"))
    status: Mapped[OportunidadeStatus] = coluna_enum(OportunidadeStatus, 10, default=OportunidadeStatus.ABERTA)
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    contato_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("contatos.id"))
    responsavel_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    # Id da oportunidade no CRM de origem (integração). Único por empresa.
    codigo_externo: Mapped[str | None] = mapped_column(String(80))
    produto: Mapped[str | None] = mapped_column(String(120))
    # Nova venda, Upgrade, Renovação...
    tipo: Mapped[str | None] = mapped_column(String(30))
    mensalidade: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    instalacao: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    # Só o id (sem relacionamento, como no Java): o lead que gerou esta oportunidade.
    # use_alter: leads e oportunidades apontam uma para a outra; isto só evita o ciclo nos metadados.
    lead_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("leads.id", use_alter=True, name="oportunidades_lead_id_fkey"))
    # Prazo do contrato em meses (usado no total da proposta).
    prazo_meses: Mapped[int | None] = mapped_column(Integer)
    previsao_fechamento: Mapped[dt.date | None] = mapped_column(Date)
    origem: Mapped[str | None] = mapped_column(String(60))
    # Detalhe livre da perda; o motivo (da lista da empresa) fica em motivo_perda.
    detalhe_perda: Mapped[str | None] = mapped_column(String(500))
    motivo_perda: Mapped[str | None] = mapped_column(String(200))
    etapa_desde: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    fechada_em: Mapped[dt.datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    # Valores dos campos personalizados (JSON {"<id do campo>": valor}).
    extras: Mapped[str | None] = mapped_column(String(8000))
    # Previsão de vendas e aprovação de desconto.
    categoria_previsao: Mapped[OportunidadeCategoria | None] = coluna_enum(OportunidadeCategoria, 12)
    aprovacao_status: Mapped[OportunidadeAprovacao | None] = coluna_enum(OportunidadeAprovacao, 10)
    aprovacao_desconto: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    aprovacao_por_id: Mapped[int | None] = mapped_column(BigInteger)
    aprovacao_em: Mapped[dt.datetime | None] = mapped_column(DateTime)
    aprovacao_obs: Mapped[str | None] = mapped_column(String(300))

    etapa: Mapped["Etapa"] = relationship(foreign_keys=[etapa_id])
    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])
    contato: Mapped["Contato | None"] = relationship(foreign_keys=[contato_id])
    responsavel: Mapped["Usuario"] = relationship(foreign_keys=[responsavel_id])

    @validates("etapa", "etapa_id")
    def _ao_trocar_etapa(self, _chave, valor):
        self.etapa_desde = agora()
        return valor

    @property
    def categoria(self) -> OportunidadeCategoria:
        return OportunidadeCategoria.PIPELINE if self.categoria_previsao is None else self.categoria_previsao

    @categoria.setter
    def categoria(self, valor: OportunidadeCategoria | None) -> None:
        self.categoria_previsao = valor


@event.listens_for(Oportunidade, "before_update")
def _ao_atualizar(_mapper, _conexao, alvo: Oportunidade):
    if foi_alterado(alvo):
        alvo.atualizado_em = agora()


class EventoOportunidadeTipo(EnumTexto):
    CRIADA = "CRIADA"
    AVANCOU = "AVANCOU"
    VOLTOU = "VOLTOU"
    VALOR_SUBIU = "VALOR_SUBIU"
    VALOR_CAIU = "VALOR_CAIU"
    ESCORREGOU = "ESCORREGOU"
    ANTECIPOU = "ANTECIPOU"
    GANHA = "GANHA"
    PERDIDA = "PERDIDA"
    REABERTA = "REABERTA"


class EventoOportunidade(DaEmpresa, Base):
    """Mudança relevante numa oportunidade, para a inspeção do pipeline ("o que mudou na semana").

    Construtor Java: EventoOportunidade(oportunidadeId, responsavelId, usuarioId, tipo, antes, depois,
    valorAntes, valorDepois) -> os mesmos nomes em snake_case. `antes` e `depois` são cortados em 120.
    Só ids, sem relacionamentos (como no Java; a tabela não tem chaves estrangeiras para eles).
    """

    __tablename__ = "oportunidade_eventos"

    Tipo = EventoOportunidadeTipo

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    oportunidade_id: Mapped[int] = mapped_column(BigInteger)
    responsavel_id: Mapped[int | None] = mapped_column(BigInteger)
    usuario_id: Mapped[int | None] = mapped_column(BigInteger)
    tipo: Mapped[EventoOportunidadeTipo] = coluna_enum(EventoOportunidadeTipo, 12)
    antes: Mapped[str | None] = mapped_column(String(120))
    depois: Mapped[str | None] = mapped_column(String(120))
    valor_antes: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    valor_depois: Mapped[Decimal | None] = mapped_column(Numeric(15, 2))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    @validates("antes", "depois")
    def _cortar(self, _chave, valor):
        return cortar(valor, 120)


class HistoricoOportunidade(DaEmpresa, Base):
    """Linha do tempo automática da oportunidade (criação, mudança de etapa, valor, ganho, perda...).

    Construtor Java: HistoricoOportunidade(oportunidade, usuario, texto) -> os mesmos nomes.
    O texto é cortado em 400.
    """

    __tablename__ = "oportunidade_historico"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    oportunidade_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    texto: Mapped[str] = mapped_column(String(400))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    oportunidade: Mapped["Oportunidade"] = relationship(foreign_keys=[oportunidade_id])
    usuario: Mapped["Usuario"] = relationship(foreign_keys=[usuario_id])

    @validates("texto")
    def _cortar(self, _chave, valor):
        return cortar(valor, 400)
