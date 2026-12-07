"""Consultas de oportunidades usadas por vários serviços (quadro, painel, previsão, metas...).
O parâmetro `escopo` é o Escopo de responsáveis visíveis: é assim que o vendedor fica restrito à própria carteira."""
from __future__ import annotations

import datetime as dt
from typing import Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from vantia.modelos import Oportunidade, OportunidadeAprovacao, OportunidadeStatus
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.db import db

# O que a resposta (dto) lê de cada oportunidade: carregado junto, numa consulta só.
JUNTA = (joinedload(Oportunidade.etapa), joinedload(Oportunidade.responsavel),
         joinedload(Oportunidade.organizacao), joinedload(Oportunidade.contato))


def _lista(consulta) -> list[Oportunidade]:
    return list(db().execute(consulta.options(*JUNTA)).scalars())


def por_codigo_externo(codigo: str) -> Oportunidade | None:
    return db().execute(select(Oportunidade).where(Oportunidade.codigo_externo == codigo)).scalars().first()


def abertas(escopo: Escopo) -> list[Oportunidade]:
    return _lista(select(Oportunidade).where(Oportunidade.status == OportunidadeStatus.ABERTA,
                                             escopo.filtrar(Oportunidade.responsavel_id))
                  .order_by(Oportunidade.atualizado_em.desc()))


def fechadas_no_periodo(status: Iterable[OportunidadeStatus], de: dt.datetime, ate: dt.datetime, escopo: Escopo) -> list[Oportunidade]:
    """Fechadas (ganhas/perdidas) no período, para painel e relatórios."""
    return _lista(select(Oportunidade).where(Oportunidade.status.in_(list(status)), Oportunidade.fechada_em >= de,
                                             Oportunidade.fechada_em < ate, escopo.filtrar(Oportunidade.responsavel_id)))


def criadas_no_periodo(de: dt.datetime, ate: dt.datetime, escopo: Escopo) -> list[Oportunidade]:
    return _lista(select(Oportunidade).where(Oportunidade.criado_em >= de, Oportunidade.criado_em < ate,
                                             escopo.filtrar(Oportunidade.responsavel_id)))


def aprovacoes_pendentes(escopo: Escopo) -> list[Oportunidade]:
    """Descontos aguardando aprovação, para a gestão."""
    return _lista(select(Oportunidade).where(Oportunidade.aprovacao_status == OportunidadeAprovacao.PENDENTE,
                                             Oportunidade.status == OportunidadeStatus.ABERTA,
                                             escopo.filtrar(Oportunidade.responsavel_id))
                  .order_by(Oportunidade.atualizado_em))


def abertas_com_previsao(de: dt.date, ate: dt.date, vencidas: bool, escopo: Escopo) -> list[Oportunidade]:
    """Previsão: abertas com previsão de fechamento no período (e, se pedido, as vencidas antes dele)."""
    filtros = [Oportunidade.status == OportunidadeStatus.ABERTA, Oportunidade.previsao_fechamento.is_not(None),
               Oportunidade.previsao_fechamento <= ate, escopo.filtrar(Oportunidade.responsavel_id)]
    if not vencidas:
        filtros.append(Oportunidade.previsao_fechamento >= de)
    return _lista(select(Oportunidade).where(*filtros).order_by(Oportunidade.previsao_fechamento, Oportunidade.id))


def ganhas_entre(de: dt.datetime, ate: dt.datetime, escopo: Escopo) -> list[Oportunidade]:
    return _lista(select(Oportunidade).where(Oportunidade.status == OportunidadeStatus.GANHA, Oportunidade.fechada_em >= de,
                                             Oportunidade.fechada_em < ate, escopo.filtrar(Oportunidade.responsavel_id))
                  .order_by(Oportunidade.fechada_em))


def abertas_sem_previsao(escopo: Escopo) -> int:
    return db().execute(select(func.count()).select_from(Oportunidade).where(
        Oportunidade.status == OportunidadeStatus.ABERTA, Oportunidade.previsao_fechamento.is_(None),
        escopo.filtrar(Oportunidade.responsavel_id))).scalar_one()
