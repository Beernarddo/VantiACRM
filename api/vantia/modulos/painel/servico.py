"""Números do painel (início) e dos relatórios. Vendedor vê só os próprios números.
Serviço secundário do pacote: visao_geral.py (VisaoGeralService)."""
from __future__ import annotations

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable

from sqlalchemy import select

from vantia.modelos import Atividade, AtividadeTipo, Etapa, Oportunidade, OportunidadeStatus, Usuario
from vantia.modulos.atividade import servico as atividades
from vantia.modulos.oportunidade import consultas
from vantia.modulos.oportunidade.servico import arredondar
from vantia.nucleo.acesso import Escopo, eu, exigir_gestao
from vantia.nucleo.comum import agora, hoje, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido

# Oportunidade sem mudar de etapa há este tanto de dias conta como "parada".
DIAS_PARADA = 14
_FECHADAS = (OportunidadeStatus.GANHA, OportunidadeStatus.PERDIDA)
_CENTAVO = Decimal("0.01")


def soma(ops) -> Decimal:
    return sum((o.valor for o in ops), Decimal("0"))


def percentual(parte: int, todo: int) -> int | None:
    """None quando não há base (nenhuma fechada): a tela mostra "—" em vez de 0%."""
    return None if todo == 0 else arredondar(100.0 * parte / todo)


def ponderado(abertas: list[Oportunidade]) -> Decimal:
    return sum(((o.valor * o.etapa.probabilidade / Decimal("100")).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
                for o in abertas), Decimal("0"))


def por_etapa(abertas: list[Oportunidade]) -> list[dict]:
    grupos: dict[int, list[Oportunidade]] = {}
    for o in abertas:
        grupos.setdefault(o.etapa_id, []).append(o)
    lista = []
    for e in db().execute(select(Etapa).order_by(Etapa.ordem, Etapa.id)).scalars():
        ops = grupos.get(e.id, [])
        lista.append({"etapa": ref(e), "probabilidade": e.probabilidade, "quantidade": len(ops), "valor": soma(ops)})
    return lista


def painel() -> dict:
    resp = Escopo.visivel()
    momento = agora()
    ini_mes = dt.datetime.combine(hoje().replace(day=1), dt.time.min)
    fim_mes = dt.datetime(ini_mes.year + 1, 1, 1) if ini_mes.month == 12 else dt.datetime(ini_mes.year, ini_mes.month + 1, 1)

    abertas = consultas.abertas(resp)
    limite = momento - dt.timedelta(days=DIAS_PARADA)
    paradas = sum(1 for o in abertas if o.etapa_desde < limite)
    fechadas = consultas.fechadas_no_periodo(_FECHADAS, ini_mes, fim_mes, resp)
    ganhas = [o for o in fechadas if o.status == OportunidadeStatus.GANHA]
    # "Minhas próximas" é sempre do usuário logado, mesmo para gestor.
    proximas = atividades.pendentes_entre(atividades.INICIO, atividades.FIM, Escopo.de(eu().id), 8)
    return {"abertas": len(abertas), "valorAberto": soma(abertas), "valorPonderado": ponderado(abertas),
            "ganhasMes": len(ganhas), "valorGanhoMes": soma(ganhas), "perdidasMes": len(fechadas) - len(ganhas),
            "conversaoMes": percentual(len(ganhas), len(fechadas)),
            "atividadesAtrasadas": atividades.contar_atrasadas(momento, resp), "paradas": paradas,
            "porEtapa": por_etapa(abertas), "minhasProximas": [atividades.dto(a) for a in proximas]}


def _mais_meses(d: dt.date, meses: int) -> dt.date:
    """O plusMonths do Java: dia que não existe no mês de destino vira o último dia dele."""
    total = d.year * 12 + d.month - 1 + meses
    ano, mes = divmod(total, 12)
    primeiro_seguinte = dt.date(ano + (mes == 11), (mes + 1) % 12 + 1, 1)
    return dt.date(ano, mes + 1, min(d.day, (primeiro_seguinte - dt.timedelta(days=1)).day))


def _linha(v: dict, criadas: list[Oportunidade], fechadas: list[Oportunidade], feitas: list[Atividade]) -> dict:
    ganhas = [o for o in fechadas if o.status == OportunidadeStatus.GANHA]
    valor_ganho = soma(ganhas)
    ticket = Decimal("0") if not ganhas else (valor_ganho / len(ganhas)).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
    return {"vendedor": v, "criadas": len(criadas), "ganhas": len(ganhas), "valorGanho": valor_ganho,
            "perdidas": len(fechadas) - len(ganhas), "conversao": percentual(len(ganhas), len(fechadas)),
            "ticketMedio": ticket, "atividades": len(feitas),
            "ligacoes": sum(1 for a in feitas if a.tipo == AtividadeTipo.LIGACAO)}


def _por_valor_e_nome(linhas: list[dict]) -> list[dict]:
    return sorted(linhas, key=lambda x: (-x["valorGanho"], x["vendedor"]["nome"]))


def _por_grupo(criadas: list[Oportunidade], fechadas: list[Oportunidade], campo: Callable[[Oportunidade], str | None]) -> list[dict]:
    """Mesmos números do vendedor, agrupados por um texto da oportunidade (origem, produto, tipo)."""
    def chave(o: Oportunidade) -> str:
        v = campo(o)
        return "(não informado)" if v is None or not v.strip() else v.strip()

    c: dict[str, list] = {}
    f: dict[str, list] = {}
    for o in criadas:
        c.setdefault(chave(o), []).append(o)
    for o in fechadas:
        f.setdefault(chave(o), []).append(o)
    return _por_valor_e_nome([_linha({"id": None, "nome": n}, c.get(n, []), f.get(n, []), []) for n in sorted(set(c) | set(f))])


def _inicio_do_trecho(d: dt.date, agrupamento: str) -> dt.date:
    if agrupamento == "SEMANA":
        return d - dt.timedelta(days=d.weekday())  # segunda-feira
    return d.replace(day=1) if agrupamento == "MES" else d


def _proximo_trecho(d: dt.date, agrupamento: str) -> dt.date:
    if agrupamento == "SEMANA":
        return d + dt.timedelta(weeks=1)
    return _mais_meses(d, 1) if agrupamento == "MES" else d + dt.timedelta(days=1)


def _evolucao(de: dt.date, ate: dt.date, agrupamento: str, criadas: list[Oportunidade], fechadas: list[Oportunidade]) -> list[dict]:
    """Criadas contam na data de criação; ganhas e perdidas, na data do fechamento. Trechos vazios entram com zero."""
    c: dict[dt.date, int] = {}
    f: dict[dt.date, list] = {}
    for o in criadas:
        k = _inicio_do_trecho(o.criado_em.date(), agrupamento)
        c[k] = c.get(k, 0) + 1
    for o in fechadas:
        f.setdefault(_inicio_do_trecho(o.fechada_em.date(), agrupamento), []).append(o)
    pontos = []
    d = _inicio_do_trecho(de, agrupamento)
    while d <= ate:
        fech = f.get(d, [])
        ganhas = [o for o in fech if o.status == OportunidadeStatus.GANHA]
        pontos.append({"inicio": d, "criadas": c.get(d, 0), "ganhas": len(ganhas), "perdidas": len(fech) - len(ganhas),
                       "valorGanho": soma(ganhas)})
        d = _proximo_trecho(d, agrupamento)
    return pontos


def relatorio(de: dt.date | None, ate: dt.date | None) -> dict:
    """Relatório por vendedor no período [de, ate] (datas inclusivas). Só gestor e administrador.
    porOrigem/porProduto/porTipo usam a mesma linha do vendedor (sem id; atividades ficam em 0,
    porque atividade não tem origem nem produto). agrupamento = DIA, SEMANA ou MES."""
    exigir_gestao()
    if de is None or ate is None:
        raise invalido("Informe o período.")
    if ate < de:
        raise invalido("A data final é antes da inicial.")
    if _mais_meses(de, 24) < ate:
        raise invalido("Período máximo: 2 anos.")
    ini = dt.datetime.combine(de, dt.time.min)
    fim = dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)

    vis = Escopo.visivel()
    criadas = consultas.criadas_no_periodo(ini, fim, vis)
    fechadas = consultas.fechadas_no_periodo(_FECHADAS, ini, fim, vis)
    feitas = atividades.concluidas_no_periodo(ini, fim, vis)

    nomes: dict[int, dict] = {}
    for u in db().execute(select(Usuario).order_by(Usuario.nome)).scalars():
        if u.ativo and vis.inclui(u.id):
            nomes[u.id] = ref(u)
    for x in (*criadas, *fechadas, *feitas):
        nomes.setdefault(x.responsavel_id, ref(x.responsavel))

    linhas = _por_valor_e_nome([_linha(v, [o for o in criadas if o.responsavel_id == i],
                                       [o for o in fechadas if o.responsavel_id == i],
                                       [a for a in feitas if a.responsavel_id == i]) for i, v in nomes.items()])
    total = _linha({"id": None, "nome": "Total"}, criadas, fechadas, feitas)

    perdas: dict[str, list] = {}
    for o in fechadas:
        if o.status == OportunidadeStatus.PERDIDA:
            perdas.setdefault("(sem motivo)" if o.motivo_perda is None else o.motivo_perda.strip(), []).append(o)
    motivos = sorted(({"motivo": k, "quantidade": len(v), "valor": soma(v)} for k, v in perdas.items()),
                     key=lambda m: -m["quantidade"])

    agrupamento = "DIA" if de + dt.timedelta(days=31) > ate else "SEMANA" if de + dt.timedelta(days=183) > ate else "MES"
    return {"de": de, "ate": ate, "vendedores": linhas, "total": total, "motivosPerda": motivos,
            "porOrigem": _por_grupo(criadas, fechadas, lambda o: o.origem),
            "porProduto": _por_grupo(criadas, fechadas, lambda o: o.produto),
            "porTipo": _por_grupo(criadas, fechadas, lambda o: o.tipo),
            "agrupamento": agrupamento, "evolucao": _evolucao(de, ate, agrupamento, criadas, fechadas)}
