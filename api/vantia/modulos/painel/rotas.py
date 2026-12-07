"""Painel (início), Visão Geral e relatórios (vendas por vendedor e inspeção do pipeline)."""
import datetime as dt

from fastapi import Query

from vantia.modulos.oportunidade import inspecao as inspecoes
from vantia.modulos.painel import servico, visao_geral as visoes
from vantia.nucleo.rotas import Rotas

r = Rotas("/api", etiqueta="painel")


@r.get("/visao-geral")
def visao_geral(de: dt.date | None = None, ate: dt.date | None = None,
                responsavel_id: int | None = Query(None, alias="responsavelId")):
    """de/ate opcionais (sem eles = todo o período)."""
    return visoes.calcular(de, ate, responsavel_id)


@r.get("/painel")
def painel():
    return servico.painel()


@r.get("/relatorios/vendas")
def relatorio(de: dt.date | None = None, ate: dt.date | None = None):
    return servico.relatorio(de, ate)


@r.get("/relatorios/inspecao")
def inspecao(de: dt.date | None = None, ate: dt.date | None = None,
             responsavel_id: int | None = Query(None, alias="responsavelId")):
    """Inspeção do pipeline: o que mudou no período (padrão: últimos 7 dias)."""
    return inspecoes.inspecionar(de, ate, responsavel_id)
