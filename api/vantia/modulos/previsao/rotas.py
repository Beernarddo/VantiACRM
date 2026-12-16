"""Previsão de vendas do mês e ajuste do gestor."""
from fastapi import Query

from vantia.modulos.previsao import servico
from vantia.modulos.previsao.servico import AjusteReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/previsao")


@r.get("")
def calcular(mes: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
             vencidas: bool = False):
    """mes = AAAA-MM (padrão: mês atual). vencidas=true: no mês atual, inclui as abertas com previsão vencida."""
    return servico.calcular(mes, responsavel_id, vencidas)


@r.put("/{mes}/ajustes/{usuario_id}", status=204)
def ajustar(mes: str, usuario_id: int, req: AjusteReq):
    """Ajuste do gestor. {"valor": null} remove o ajuste."""
    servico.ajustar(mes, usuario_id, req)
