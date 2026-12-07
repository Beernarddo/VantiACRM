"""Visão Geral (como a do Nexo): atividades e oportunidades num período, com filtro de
responsável. Vendedor vê só os próprios números."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Callable

from vantia.modelos import AtividadeResultadoLigacao, AtividadeTipo, OportunidadeStatus
from vantia.modulos.atividade import servico as atividades
from vantia.modulos.oportunidade import consultas
from vantia.modulos.painel import servico as painel
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.comum import agora, hoje, ref
from vantia.nucleo.erros import invalido


def calcular(de: dt.date | None, ate: dt.date | None, responsavel_id: int | None) -> dict:
    """de/ate nulos = todo o período. Datas inclusivas."""
    if de is not None and ate is not None and ate < de:
        raise invalido("A data final é antes da inicial.")
    resp = Escopo.com_filtro(responsavel_id)
    ini = atividades.INICIO if de is None else dt.datetime.combine(de, dt.time.min)
    fim = atividades.FIM if ate is None else dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)
    return {"de": de, "ate": ate, "atividades": _atividades(ini, fim, resp), "oportunidades": _oportunidades(ini, fim, resp)}


def _agrupar(itens: list, valor: Callable) -> list[dict]:
    grupos: dict[int, list] = {}
    for i in itens:
        grupos.setdefault(i.responsavel_id, []).append(i)
    lista = [{"responsavel": ref(g[0].responsavel), "quantidade": len(g), "valor": sum((valor(i) for i in g), Decimal("0"))}
             for g in grupos.values()]
    return sorted(lista, key=lambda p: (-p["quantidade"], p["responsavel"]["nome"]))


def _atividades(ini: dt.datetime, fim: dt.datetime, resp: Escopo) -> dict:
    momento = agora()
    amanha = dt.datetime.combine(hoje() + dt.timedelta(days=1), dt.time.min)
    feitas = atividades.concluidas_no_periodo(ini, fim, resp)
    return {"atrasadas": atividades.contar_atrasadas(momento, resp),
            "hoje": atividades.contar_pendentes_entre(momento, amanha, resp),
            "proximos7Dias": atividades.contar_pendentes_entre(amanha, amanha + dt.timedelta(days=7), resp),
            "concluidas": len(feitas),
            "ligacoes": sum(1 for a in feitas if a.tipo == AtividadeTipo.LIGACAO),
            "ligacoesAtendidas": sum(1 for a in feitas if a.resultado_ligacao == AtividadeResultadoLigacao.ATENDEU),
            "concluidasPorTipo": [{"chave": t.name, "quantidade": sum(1 for a in feitas if a.tipo == t)} for t in AtividadeTipo],
            "concluidasPorResponsavel": _agrupar(feitas, lambda a: Decimal("0"))}


def _oportunidades(ini: dt.datetime, fim: dt.datetime, resp: Escopo) -> dict:
    abertas = consultas.abertas(resp)
    fechadas = consultas.fechadas_no_periodo((OportunidadeStatus.GANHA, OportunidadeStatus.PERDIDA), ini, fim, resp)
    ganhas = [o for o in fechadas if o.status == OportunidadeStatus.GANHA]
    return {"abertas": len(abertas), "valorAberto": painel.soma(abertas), "valorPonderado": painel.ponderado(abertas),
            "criadas": len(consultas.criadas_no_periodo(ini, fim, resp)), "ganhas": len(ganhas),
            "valorGanho": painel.soma(ganhas), "perdidas": len(fechadas) - len(ganhas),
            "conversao": painel.percentual(len(ganhas), len(fechadas)),
            "porEtapa": painel.por_etapa(abertas), "abertasPorResponsavel": _agrupar(abertas, lambda o: o.valor)}
