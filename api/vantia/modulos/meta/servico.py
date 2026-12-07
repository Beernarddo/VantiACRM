"""Metas do mês e ranking (realizado x meta). Todos veem o ranking da empresa (como a disputa do
Nexo); gestor com time vê o próprio time. Só administrador e gestor definem metas."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from sqlalchemy import select

from vantia.modelos import Meta, OportunidadeStatus, Papel, Usuario
from vantia.modulos.oportunidade import consultas
from vantia.modulos.oportunidade.servico import arredondar
from vantia.modulos.previsao.servico import mes_de, pct, proximo_mes
from vantia.nucleo.acesso import GESTOR, VENDEDOR, Escopo, eu, exigir_gestao, ids_visiveis
from vantia.nucleo.comum import Req, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido


class MetaReq(Req):
    usuario_id: int | None = None
    meta_valor: Decimal | None = None
    meta_quantidade: int | None = None


def _pessoas_do_ranking() -> list[Usuario]:
    """Quem pode entrar no ranking: usuários ativos, no escopo do gestor com time."""
    visiveis = ids_visiveis() if eu().papel == GESTOR else None
    return [u for u in db().execute(select(Usuario).order_by(Usuario.nome)).scalars()
            if u.ativo and (visiveis is None or u.id in visiveis)]


def _do_mes(mes: str) -> dict[int, Meta]:
    return {m.usuario_id: m for m in db().execute(select(Meta).where(Meta.mes == mes)).scalars()}


def ranking(mes_texto: str | None) -> dict:
    inicio = mes_de(mes_texto, aparar=False)
    mes = inicio.strftime("%Y-%m")
    pessoas = _pessoas_do_ranking()
    metas = _do_mes(mes)
    ids = [u.id for u in pessoas]
    ganhas = [] if not ids else consultas.fechadas_no_periodo(
        [OportunidadeStatus.GANHA], dt.datetime.combine(inicio, dt.time.min),
        dt.datetime.combine(proximo_mes(inicio), dt.time.min), Escopo(False, ids))

    linhas = []
    meta_total = ganho_total = Decimal("0")
    for u in pessoas:
        m = metas.get(u.id)
        dele = [o for o in ganhas if o.responsavel_id == u.id]
        valor = sum((o.valor for o in dele), Decimal("0"))
        meta_valor = None if m is None else m.meta_valor
        meta_qtd = None if m is None else m.meta_quantidade
        # Administrador só entra no ranking se também vende (tem meta ou venda no mês).
        if u.papel == Papel.ADMIN and m is None and not dele:
            continue
        if meta_valor is not None:
            meta_total += meta_valor
        ganho_total += valor
        linhas.append({"posicao": 0, "usuario": ref(u), "metaValor": meta_valor, "metaQuantidade": meta_qtd,
                       "valorGanho": valor, "ganhas": len(dele), "pctValor": pct(valor, meta_valor),
                       "pctQuantidade": None if not meta_qtd else arredondar(100.0 * len(dele) / meta_qtd)})
    # Ranking: primeiro quem vendeu; entre eles, quem tem meta pelo % atingido, depois pelo valor ganho.
    linhas.sort(key=lambda x: (0 if x["valorGanho"] > 0 else 1, 1 if x["pctValor"] is None else 0,
                               0 if x["pctValor"] is None else -x["pctValor"], -x["valorGanho"], x["usuario"]["nome"]))
    for i, x in enumerate(linhas, start=1):
        x["posicao"] = i
    return {"mes": mes, "linhas": linhas, "metaTotal": meta_total, "ganhoTotal": ganho_total,
            "pctTotal": pct(ganho_total, meta_total), "podeEditar": eu().papel != VENDEDOR}


def definir(mes_texto: str | None, lista: list[MetaReq]) -> dict:
    """Grava as metas do mês (só quem veio na lista é alterado; meta vazia apaga)."""
    exigir_gestao()
    mes = mes_de(mes_texto, aparar=False).strftime("%Y-%m")
    permitidos = {u.id for u in _pessoas_do_ranking()}
    atuais = _do_mes(mes)
    for r in lista:
        if (r.meta_valor is not None and r.meta_valor < 0) or (r.meta_quantidade is not None and r.meta_quantidade < 0):
            raise invalido("Meta inválida.")
        if r.usuario_id is None or r.usuario_id not in permitidos:
            raise invalido("Pessoa fora da sua equipe.")
        vazia = not r.meta_valor and not r.meta_quantidade
        m = atuais.get(r.usuario_id)
        if vazia:
            if m is not None:
                db().delete(m)
            continue
        if m is None:
            m = Meta(usuario_id=r.usuario_id, mes=mes)
            db().add(m)
        m.meta_valor = r.meta_valor
        m.meta_quantidade = r.meta_quantidade
    db().flush()
    return ranking(mes_texto)
