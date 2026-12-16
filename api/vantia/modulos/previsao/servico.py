"""Previsão de vendas do mês (forecast), por vendedor: ganho no mês + oportunidades abertas com
previsão de fechamento no mês, separadas pela categoria que o vendedor dá (Compromisso, Melhor
caso, Pipeline; "Fora da previsão" não conta). Previsão = ganho + compromisso. O gestor pode
ajustar o número de cada vendedor ("acredito em X"), e o ajuste substitui o calculado no total.
No mês corrente, as abertas com previsão vencida (de meses anteriores) só entram se pedido (vencidas=True);
sem isso a tela mostra só o mês, e informa quantas vencidas ficaram de fora."""
from __future__ import annotations

import datetime as dt
import re
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from vantia.modelos import AjustePrevisao, Meta, Oportunidade, OportunidadeCategoria, Papel, Usuario
from vantia.modulos.oportunidade import consultas
from vantia.modulos.oportunidade import servico as oportunidades
from vantia.nucleo.acesso import Escopo, eu, exigir_gestao, ve_tudo
from vantia.nucleo.comum import Req, buscar, hoje, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido

Categoria = OportunidadeCategoria
_MES = re.compile(r"(\d{4})-(\d{2})")


class AjusteReq(Req):
    valor: Decimal | None = None
    observacao: str | None = None


def mes_de(texto: str | None, aparar: bool = True) -> dt.date:
    """ "AAAA-MM" (vazio = mês atual) -> o dia 1 do mês. É o YearMonth.parse do Java."""
    if texto is None or not texto.strip():
        return hoje().replace(day=1)
    m = _MES.fullmatch(texto.strip() if aparar else texto)
    if m is None or not 1 <= int(m.group(2)) <= 12 or int(m.group(1)) < 1:
        raise invalido("Mês inválido (use AAAA-MM).")
    return dt.date(int(m.group(1)), int(m.group(2)), 1)


def proximo_mes(d: dt.date) -> dt.date:
    return dt.date(d.year + 1, 1, 1) if d.month == 12 else dt.date(d.year, d.month + 1, 1)


def pct(v: Decimal, meta: Decimal | None) -> int | None:
    if meta is None or meta == 0:
        return None
    return int((v * 100 / meta).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _soma(ops: list[Oportunidade], usuario_id: int, cat: OportunidadeCategoria | None) -> Decimal:
    return sum((o.valor for o in ops if o.responsavel_id == usuario_id and (cat is None or o.categoria == cat)), Decimal("0"))


_SOMADOS = ("ganho", "compromisso", "melhorCaso", "pipeline", "previsao")


def calcular(mes_texto: str | None, responsavel_id: int | None, vencidas: bool = False) -> dict:
    de = mes_de(mes_texto)
    mes = de.strftime("%Y-%m")
    seguinte = proximo_mes(de)
    ate = seguinte - dt.timedelta(days=1)
    resp = Escopo.com_filtro(responsavel_id)
    corrente = de == hoje().replace(day=1)
    todas = consultas.abertas_com_previsao(de, ate, corrente, resp)
    fora = [o for o in todas if o.previsao_fechamento < de]   # vencidas de meses anteriores (só no mês corrente)
    abertas = todas if vencidas else [o for o in todas if o.previsao_fechamento >= de]
    ganhas = consultas.ganhas_entre(dt.datetime.combine(de, dt.time.min), dt.datetime.combine(seguinte, dt.time.min), resp)
    meta_por = {m.usuario_id: m for m in db().execute(select(Meta).where(Meta.mes == mes)).scalars()}
    ajuste_por = {a.usuario_id: a for a in db().execute(select(AjustePrevisao).where(AjustePrevisao.mes == mes)).scalars()}

    # Quem aparece: vendedores e gestores ativos no escopo; admin só se tiver número no mês.
    todos = {u.id: u for u in db().execute(select(Usuario).order_by(Usuario.nome)).scalars()}
    com_dados = {o.responsavel_id for o in abertas} | {o.responsavel_id for o in ganhas} | set(meta_por) | set(ajuste_por)
    pessoas = sorted((u for u in todos.values()
                      if resp.inclui(u.id) and (u.id in com_dados or (u.ativo and u.papel != Papel.ADMIN))),
                     key=lambda u: u.nome.lower())

    linhas = []
    for u in pessoas:
        ganho = _soma(ganhas, u.id, None)
        comp = _soma(abertas, u.id, Categoria.COMPROMISSO)
        previsao = ganho + comp
        aj = ajuste_por.get(u.id)
        fim = previsao if aj is None else aj.valor
        m = meta_por.get(u.id)
        meta = None if m is None else m.meta_valor
        linhas.append({"vendedor": {"id": u.id, "nome": u.nome}, "meta": meta, "ganho": ganho, "compromisso": comp,
                       "melhorCaso": _soma(abertas, u.id, Categoria.MELHOR_CASO),
                       "pipeline": _soma(abertas, u.id, Categoria.PIPELINE), "previsao": previsao,
                       "ajuste": None if aj is None else aj.valor, "observacaoAjuste": None if aj is None else aj.observacao,
                       "ajustadoPor": None if aj is None else ref(todos.get(aj.ajustado_por_id)),
                       "previsaoFinal": fim, "pctMeta": pct(fim, meta),
                       "abertas": sum(1 for o in abertas if o.responsavel_id == u.id and o.categoria != Categoria.OMITIDA)})
    meta_total = sum((x["meta"] for x in linhas if x["meta"] is not None), Decimal("0")) or None
    fim_total = sum((x["previsaoFinal"] for x in linhas), Decimal("0"))
    total = {"vendedor": None, "meta": meta_total, **{k: sum((x[k] for x in linhas), Decimal("0")) for k in _SOMADOS},
             "ajuste": None, "observacaoAjuste": None, "ajustadoPor": None, "previsaoFinal": fim_total,
             "pctMeta": pct(fim_total, meta_total), "abertas": sum(x["abertas"] for x in linhas)}
    return {"mes": mes, "vendedores": linhas, "total": total, "oportunidades": [oportunidades.dto(o) for o in abertas],
            "semPrevisao": consultas.abertas_sem_previsao(resp), "podeAjustar": ve_tudo(),
            "vencidas": len(fora), "comVencidas": vencidas and bool(fora)}


def ajustar(mes_texto: str | None, usuario_id: int, r: AjusteReq | None) -> None:
    """Ajuste do gestor para um vendedor no mês. valor None = volta ao calculado."""
    exigir_gestao()
    mes = mes_de(mes_texto).strftime("%Y-%m")
    u = buscar(Usuario, usuario_id, "Usuário")
    if not Escopo.visivel().inclui(u.id):
        raise NegocioException.nao_encontrado("Usuário")
    atual = db().execute(select(AjustePrevisao).where(AjustePrevisao.mes == mes, AjustePrevisao.usuario_id == usuario_id)).scalars().first()
    if r is None or r.valor is None:
        if atual is not None:
            db().delete(atual)
        return
    if r.valor < 0:
        raise invalido("O ajuste não pode ser negativo.")
    obs = None if r.observacao is None or not r.observacao.strip() else r.observacao.strip()[:300]
    a = atual if atual is not None else AjustePrevisao(mes=mes, usuario_id=usuario_id)
    a.ajustar(r.valor, obs, eu().id)
    db().add(a)
