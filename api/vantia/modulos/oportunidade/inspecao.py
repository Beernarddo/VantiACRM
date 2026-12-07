"""Inspeção do pipeline: grava as mudanças relevantes (etapa, valor, previsão de fechamento,
resultado) e mostra o que mudou num período, como na reunião semanal de vendas."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import select

from vantia.modelos import Etapa, EventoOportunidade, EventoOportunidadeTipo, Oportunidade, Usuario
from vantia.nucleo.acesso import Escopo, eu_ou_none
from vantia.nucleo.comum import hoje, ref
from vantia.nucleo.db import db

LIMITE = 500
Tipo = EventoOportunidadeTipo


def registrar(o: Oportunidade, tipo: EventoOportunidadeTipo, antes: str | None, depois: str | None,
              valor_antes: Decimal | None, valor_depois: Decimal | None) -> None:
    """Registra uma mudança. Roda na transação de quem mudou."""
    quem = eu_ou_none()
    resp = o.responsavel.id if o.responsavel is not None else o.responsavel_id
    db().add(EventoOportunidade(oportunidade_id=o.id, responsavel_id=resp, usuario_id=None if quem is None else quem.id,
                                tipo=tipo, antes=antes, depois=depois, valor_antes=valor_antes, valor_depois=valor_depois))


def etapa(o: Oportunidade, de: Etapa, para: Etapa) -> None:
    """Mudança de etapa: avançou ou voltou, pela ordem do funil."""
    registrar(o, Tipo.AVANCOU if para.ordem >= de.ordem else Tipo.VOLTOU, de.nome, para.nome, o.valor, o.valor)


def valor(o: Oportunidade, antes: Decimal | None, depois: Decimal | None) -> None:
    antes = Decimal("0") if antes is None else antes
    depois = Decimal("0") if depois is None else depois
    if depois == antes:
        return
    registrar(o, Tipo.VALOR_SUBIU if depois > antes else Tipo.VALOR_CAIU, None, None, antes, depois)


def previsao(o: Oportunidade, antes: dt.date | None, depois: dt.date | None) -> None:
    """Previsão de fechamento empurrada para depois ("escorregou") ou trazida para antes."""
    if antes is None or depois is None or antes == depois:
        return
    registrar(o, Tipo.ESCORREGOU if depois > antes else Tipo.ANTECIPOU, antes.isoformat(), depois.isoformat(), o.valor, o.valor)


def inspecionar(de: dt.date | None, ate: dt.date | None, responsavel_id: int | None) -> dict:
    if ate is None:
        ate = hoje()
    if de is None:
        de = ate - dt.timedelta(days=6)
    if de > ate:
        de, ate = ate, de
    resp = Escopo.com_filtro(responsavel_id)
    ini = dt.datetime.combine(de, dt.time.min)
    fim = dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)
    lista = list(db().execute(select(EventoOportunidade).where(
        EventoOportunidade.criado_em >= ini, EventoOportunidade.criado_em < fim, resp.filtrar(EventoOportunidade.responsavel_id))
        .order_by(EventoOportunidade.criado_em.desc(), EventoOportunidade.id.desc()).limit(LIMITE + 1)).scalars())
    cortado = len(lista) > LIMITE
    if cortado:
        lista = lista[:LIMITE]

    op_ids = {e.oportunidade_id for e in lista}
    ops = {o.id: o for o in db().execute(select(Oportunidade).where(Oportunidade.id.in_(op_ids))).scalars()} if op_ids else {}
    u_ids = {i for e in lista for i in (e.responsavel_id, e.usuario_id) if i is not None}
    us = {u.id: u for u in db().execute(select(Usuario).where(Usuario.id.in_(u_ids))).scalars()} if u_ids else {}

    contagem: dict[EventoOportunidadeTipo, list] = {}
    eventos = []
    for e in lista:
        o = ops.get(e.oportunidade_id)
        if o is None:
            continue  # excluída
        if e.tipo in (Tipo.VALOR_SUBIU, Tipo.VALOR_CAIU):
            v = abs(e.valor_depois - e.valor_antes)
        else:
            v = e.valor_depois if e.valor_depois is not None else o.valor
        c = contagem.setdefault(e.tipo, [0, Decimal("0")])
        c[0] += 1
        c[1] += v
        eventos.append({"id": e.id, "tipo": e.tipo, "oportunidade": {"id": o.id, "nome": o.titulo},
                        "responsavel": ref(us.get(e.responsavel_id)), "usuario": ref(us.get(e.usuario_id)),
                        "antes": e.antes, "depois": e.depois, "valorAntes": e.valor_antes, "valorDepois": e.valor_depois,
                        "quando": e.criado_em})
    # Na ordem do enum, como o EnumMap do Java.
    resumo = {t.name: {"quantidade": contagem[t][0], "valor": contagem[t][1]} for t in Tipo if t in contagem}
    return {"de": de, "ate": ate, "resumo": resumo, "eventos": eventos, "cortado": cortado}
