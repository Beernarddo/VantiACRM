"""Automações: regras que agem sozinhas, e o registro do que cada uma já fez."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class AutomacaoTipo(EnumTexto):
    """Gatilho da automação."""

    # Lead novo/em contato sem atualização há {dias} dias.
    LEAD_PARADO = "LEAD_PARADO"
    # Oportunidade aberta sem atualização há {dias} dias.
    OPORTUNIDADE_PARADA = "OPORTUNIDADE_PARADA"
    # Cliente ativo que passou da periodicidade de contato.
    FORA_PERIODICIDADE = "FORA_PERIODICIDADE"
    # Venda ganha: tarefa de implantação/boas-vindas.
    VENDA_GANHA = "VENDA_GANHA"
    # Oportunidade entrou na etapa {etapa_id}: follow-up.
    ENTROU_ETAPA = "ENTROU_ETAPA"
    # Campo {campo} da oportunidade foi preenchido.
    CAMPO_PREENCHIDO = "CAMPO_PREENCHIDO"


class AutomacaoAcao(EnumTexto):
    """O que a automação faz quando dispara."""

    # Cria uma tarefa para o responsável.
    TAREFA = "TAREFA"
    # Passa a oportunidade para {usuario_id} (ex.: pré-venda → vendas).
    RESPONSAVEL = "RESPONSAVEL"
    # Move a oportunidade para {etapa_destino_id}.
    ETAPA = "ETAPA"
    # Cria uma atividade de e-mail/WhatsApp com o texto do modelo {modelo_id} já preenchido.
    MENSAGEM = "MENSAGEM"


class Automacao(DaEmpresa, Base):
    """Regra que age sozinha: cria tarefa, troca responsável, muda etapa ou deixa uma mensagem pronta.

    Construtor Java: Automacao(tipo) -> `Automacao(tipo=...)`.
    etapa_id, usuario_id, etapa_destino_id e modelo_id são só ids (sem chave estrangeira no banco).
    """

    __tablename__ = "automacoes"

    Tipo = AutomacaoTipo
    Acao = AutomacaoAcao

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[AutomacaoTipo] = coluna_enum(AutomacaoTipo, 30)
    acao: Mapped[AutomacaoAcao] = coluna_enum(AutomacaoAcao, 20, default=AutomacaoAcao.TAREFA)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    dias: Mapped[int | None] = mapped_column(Integer)
    prazo_dias: Mapped[int] = mapped_column(Integer, default=0)
    etapa_id: Mapped[int | None] = mapped_column(BigInteger)
    campo: Mapped[str | None] = mapped_column(String(40))
    usuario_id: Mapped[int | None] = mapped_column(BigInteger)
    etapa_destino_id: Mapped[int | None] = mapped_column(BigInteger)
    modelo_id: Mapped[int | None] = mapped_column(BigInteger)
    titulo: Mapped[str] = mapped_column(String(160))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)


class AutomacaoExecucao(DaEmpresa, Base):
    """Marca que a regra já agiu sobre aquele alvo naquela situação (evita tarefa repetida).

    Construtor Java: AutomacaoExecucao(automacaoId, alvoId, chave) ->
    `AutomacaoExecucao(automacao_id=..., alvo_id=..., chave=...)`.
    No banco: único por (automacao_id, alvo_id, chave).
    """

    __tablename__ = "automacao_execucoes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    automacao_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("automacoes.id"))
    alvo_id: Mapped[int] = mapped_column(BigInteger)
    chave: Mapped[str] = mapped_column(String(40))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
