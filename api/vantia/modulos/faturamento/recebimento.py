"""Entrada do faturamento vindo de outro sistema (API de integração e conexões): uma linha por cliente,
mês e, se houver, contrato. Linha a linha, no mesmo padrão de leads, oportunidades e contratos
(integracao/recebimento.py): um item com erro não desfaz os outros. Reenviar SUBSTITUI o valor do mês
(não soma), então a carga pode ser repetida à vontade.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import func, or_, select

from vantia.modelos import Contrato, Organizacao
from vantia.modulos.faturamento import servico
from vantia.modulos.integracao import texto
from vantia.modulos.integracao.recebimento import (
    ATUALIZADO,
    CRIADO,
    _Entrada,
    _executar,
    _exigir_tamanho,
    _organizacao,
    _resultado,
)
from vantia.modulos.integracao.texto import limpo
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido


class FaturamentoEntrada(_Entrada):
    """Tudo texto (aceita número e mês como vierem). `mes`: "2026-07", "07/2026", "jul/26" ou "2026-07-01".
    `contrato`: número ou código externo de um contrato do cliente (opcional)."""

    empresa: str | None = None
    cnpj: str | None = None
    mes: str | None = None
    valor: str | None = None
    contrato: str | None = None
    origem: str | None = None


def faturamentos(entrada: list[FaturamentoEntrada | None] | None, ignoradas: list[str], primeira_linha: int) -> dict:
    _exigir_tamanho(entrada)
    # (cliente, mês) que mudaram: o evento sai uma vez para cada, no fim, e não a cada linha da carga.
    afetados: dict[tuple[int, dt.date], Organizacao] = {}
    itens = [_executar(primeira_linha + i, None, lambda e=e: _gravar(e, afetados)) for i, e in enumerate(entrada)]
    for (_, mes), org in afetados.items():
        servico.avisar(org, mes)
    return _resultado(itens, ignoradas)


def _gravar(e: FaturamentoEntrada | None, afetados: dict) -> tuple[int, str]:
    if e is None:
        raise invalido("Item vazio.")
    mes = servico.ler_mes(e.mes)
    if mes is None:
        raise invalido("Informe o mês do faturamento.")
    servico._exigir_nao_futuro(mes, e.mes)
    valor = texto.numero(e.valor, "valor")
    if valor is None:
        raise invalido("Informe o valor faturado.")
    servico.validar_valor(valor)
    origem = limpo(e.origem)
    if origem is not None and len(origem) > 60:
        raise invalido("Origem muito longa.")

    # Para saber se a empresa foi cadastrada por esta linha (quem fatura é cliente).
    maior_id = db().execute(select(func.coalesce(func.max(Organizacao.id), 0))).scalar_one()
    org = _organizacao(e.empresa, e.cnpj, None, None)
    if org is None:
        raise invalido("Informe a empresa ou o CNPJ do cliente.")
    id_, criou = servico.gravar(org, mes, valor, _contrato(e.contrato, org), origem)
    if org.id > maior_id:
        organizacoes.marcar_como_cliente(org)
    # Só depois de gravar: linha com erro (desfeita pelo ponto de retorno) não gera evento.
    afetados[(org.id, mes)] = org
    return id_, CRIADO if criou else ATUALIZADO


def _contrato(qual: str | None, org: Organizacao) -> int | None:
    """Contrato do cliente pelo código externo ou pelo número (nesta ordem)."""
    q = limpo(qual)
    if q is None:
        return None
    achados = db().execute(select(Contrato).where(Contrato.organizacao_id == org.id,
                                                  or_(Contrato.codigo_externo == q, Contrato.numero == q))
                           .order_by(Contrato.id)).scalars().all()
    if not achados:
        raise invalido(f"Contrato {q} não encontrado neste cliente (use o número ou o código externo do contrato).")
    return next((c for c in achados if c.codigo_externo == q), achados[0]).id
