""" "Comece por estas": pontua as oportunidades abertas por regras simples (sem IA) e devolve as
que mais pedem atenção hoje, com o porquê de cada uma.

Pontos: chance da etapa (até 25), valor em relação à maior da lista (até 20), previsão vencida
(20) ou nos próximos 7 dias (15), tarefa atrasada (15), sem próxima tarefa (15), esfriando (15),
nova sem nenhum contato feito (10).
"""
from __future__ import annotations

import math
from decimal import Decimal

from vantia.modulos.oportunidade import consultas, servico
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.comum import agora, hoje

LIMITE = 15


def do_dia(responsavel_id: int | None) -> list[dict]:
    abertas = consultas.abertas(Escopo.com_filtro(responsavel_id))
    if not abertas:
        return []
    ativ = servico.resumo_atividades(abertas)
    maior = max((o.valor for o in abertas), default=Decimal("0"))
    dia, momento = hoje(), agora()

    lista = []
    for o in abertas:
        a = ativ.get(o.id)
        d = servico.dto(o, a)
        motivos: list[str] = []
        pontos = o.etapa.probabilidade * 0.25
        if maior > 0 and o.valor > 0:
            rel = float(o.valor) / float(maior)
            pontos += math.sqrt(rel) * 20
            if rel >= 0.5:
                motivos.append("Valor alto")
        if o.previsao_fechamento is not None:
            dias = (o.previsao_fechamento - dia).days
            if dias < 0:
                pontos += 20
                motivos.append("Previsão de fechamento vencida")
            elif dias <= 7:
                pontos += 15
                motivos.append("Previsão de fechamento é hoje" if dias == 0 else f"Previsão de fechamento em {dias} dia(s)")
        pendentes = 0 if a is None else a.pendentes
        if a is not None and a.proximo_prazo is not None and a.proximo_prazo < momento:
            pontos += 15
            motivos.append("Tarefa atrasada")
        elif pendentes == 0:
            pontos += 15
            motivos.append("Sem próxima tarefa agendada")
        if d["esfriando"]:
            pontos += 15
            motivos.append(f"Esfriando: {d['diasSemAtividade']} dia(s) sem atividade")
        sem_contato = a is None or a.ultima_concluida is None
        if sem_contato and (dia - o.criado_em.date()).days <= 3:
            pontos += 10
            motivos.append("Nova: faça o primeiro contato")
        lista.append({"oportunidade": d, "pontos": servico.arredondar(pontos), "motivos": motivos})
    lista.sort(key=lambda p: (-p["pontos"], -p["oportunidade"]["valor"]))
    return lista[:LIMITE]
