"""Faturamento mensal por cliente: quanto cada organização PAGOU mês a mês (o realizado), para o pós-venda
ver quem cresceu e quem caiu. O contrato diz o valor combinado; aqui fica o que de fato foi faturado.

Um valor por (cliente, contrato, mês); sem contrato = faturamento do cliente como um todo. Lançar de novo
SUBSTITUI o valor (reenviar a carga não soma). O total do cliente no mês é a soma dos contratos.

Acesso: o mesmo dos contratos e do cadastro (organizacao/permissao.py): o responsável pelo cliente, a
gestão dele (administrador, gestor sem time, ou o gestor do time do responsável) ou qualquer um quando o
cliente ainda não tem responsável. No resumo (relatório), vale o escopo de sempre: administrador vê
tudo, gestor com time vê o time, vendedor vê a carteira dele.

Mês sem lançamento DEPOIS do primeiro mês com dado do cliente conta como zero (o cliente não faturou);
antes do primeiro, não existe (None): não entra em média nem vira "queda".
"""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import joinedload

from vantia.modelos import Contrato, Faturamento, Organizacao
from vantia.modulos.integracao import texto as conversao
from vantia.modulos.organizacao import permissao
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.comum import Req, exigir, hoje, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar

MESES_PADRAO = 13  # o mês de referência + os 12 anteriores (dá para comparar com o mesmo mês do ano passado)
MESES_MAXIMO = 60
# Queda só interessa em quem faturava algo relevante: abaixo disto no mês anterior, é ruído.
MINIMO_PARA_QUEDA = Decimal("300")
TOPO = 10
ORIGEM_MANUAL = "manual"
_SEM_ACESSO = "Só o responsável pelo cliente ou o gestor dele lança o faturamento."
_CENTAVOS = Decimal("0.01")

_MES_POR_NOME = {"jan": 1, "fev": 2, "feb": 2, "mar": 3, "abr": 4, "apr": 4, "mai": 5, "may": 5, "jun": 6, "jul": 7,
                 "ago": 8, "aug": 8, "set": 9, "sep": 9, "out": 10, "oct": 10, "nov": 11, "dez": 12, "dec": 12}


class LancarReq(Req):
    """mes: "AAAA-MM". valor: nulo apaga o lançamento. contratoId: vazio = faturamento do cliente sem contrato."""

    mes: str | None = None
    valor: Decimal | None = None
    contrato_id: int | None = None


# ---------------------------------------------------------------- mês


def ler_mes(s: str | None, campo: str = "mes") -> dt.date | None:
    """ "2026-07", "2026-07-01", "07/2026", "7/26", "jul/26", "julho de 2026", "01/07/2026" -> 01/07/2026."""
    t = conversao.limpo(s)
    if t is None:
        return None
    t = t.lower()
    ano = mes = None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(-\d{1,2})?([t ].*)?", t)
    if m:
        ano, mes = int(m.group(1)), int(m.group(2))
    if ano is None:
        m = re.fullmatch(r"(\d{1,2})[/\-](\d{4}|\d{2})", t)
        if m:
            mes, ano = int(m.group(1)), int(m.group(2))
    if ano is None:
        m = re.fullmatch(r"([^\W\d_]{3,9})\.?(?:\s*[/\-]\s*|\s+de\s+|\s+)(\d{4}|\d{2})", t)
        if m:
            mes, ano = _MES_POR_NOME.get(conversao.chave(m.group(1))[:3]), int(m.group(2))
    if ano is None and re.fullmatch(r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}", t):
        dia = conversao.data(t, campo)  # data completa: vale o mês dela
        ano, mes = dia.year, dia.month
    if ano is not None and ano < 100:
        ano += 2000
    if ano is None or mes is None or not (1 <= mes <= 12) or not (1900 <= ano <= 9999):
        raise invalido(f'Mês inválido em "{campo}": {s} (use aaaa-mm ou mm/aaaa)')
    return dt.date(ano, mes, 1)


def mes_atual() -> dt.date:
    return hoje().replace(day=1)


def mais_meses(mes: dt.date, n: int) -> dt.date:
    m = mes.year * 12 + mes.month - 1 + n
    return dt.date(m // 12, m % 12 + 1, 1)


def rotulo(mes: dt.date | None) -> str | None:
    """Como o mês sai na API: "2026-07"."""
    return None if mes is None else f"{mes.year:04d}-{mes.month:02d}"


def _exigir_nao_futuro(mes: dt.date, como_veio: str | None) -> None:
    if mes > mes_atual():
        raise invalido(f"O mês do faturamento não pode ser no futuro: {conversao.limpo(como_veio) or rotulo(mes)}")


def validar_valor(v: Decimal) -> Decimal:
    if not v.is_finite() or v < 0 or not organizacoes.cabe_em_digitos(v, 13, 2):
        raise invalido("Valor do faturamento inválido.")
    return v


def variacao(atual: Decimal | None, base: Decimal | None) -> dict | None:
    """Diferença em valor e em % contra a base. Sem base (None) não há comparação; base zero não tem %."""
    if atual is None or base is None:
        return None
    dif = atual - base
    return {"valor": dif, "pct": None if base == 0 else (dif * 100 / base).quantize(Decimal("0.1"))}


# ---------------------------------------------------------------- acesso


def _cliente(id_: int | None) -> Organizacao:
    o = db().get(Organizacao, id_) if id_ is not None else None
    if o is None:
        raise NegocioException(404, "Cliente não encontrado.")
    return o


def pode_mexer(o: Organizacao) -> bool:
    return permissao.pode_editar(o)


# ---------------------------------------------------------------- ficha do cliente


def _por_mes(organizacao_id: int) -> dict[dt.date, Decimal]:
    return {mes: total for mes, total in db().execute(
        select(Faturamento.mes, func.sum(Faturamento.valor)).where(Faturamento.organizacao_id == organizacao_id)
        .group_by(Faturamento.mes))}


def da_organizacao(organizacao_id: int, meses: int | None = None) -> dict:
    """Série mensal do cliente (soma dos contratos) terminando no último mês com dado, as comparações
    (mês anterior e mesmo mês do ano anterior), as médias e a abertura por contrato do último mês."""
    o = _cliente(organizacao_id)
    if not pode_mexer(o):
        # A ficha é base comum (todos abrem); o faturamento do cliente de outro vendedor não aparece.
        return {"podeVer": False, "podeEditar": False, "meses": [], "ultimoMes": None}
    n = min(max(MESES_PADRAO if meses is None else meses, 1), MESES_MAXIMO)
    por_mes = _por_mes(o.id)
    primeiro, ultimo = min(por_mes, default=None), max(por_mes, default=None)

    def valor(mes: dt.date) -> Decimal | None:
        if primeiro is None or mes < primeiro:
            return None
        return por_mes.get(mes, Decimal(0))

    def media(quantos: int) -> Decimal | None:
        """Média dos últimos N meses, contando só os que o cliente já tinha histórico."""
        vals = [v for v in (valor(mais_meses(ultimo, -i)) for i in range(quantos)) if v is not None]
        return (sum(vals, Decimal(0)) / len(vals)).quantize(_CENTAVOS)

    fim = ultimo or mes_atual()
    serie = [{"mes": rotulo(m), "valor": valor(m)} for m in (mais_meses(fim, i - n + 1) for i in range(n))]
    base = {"podeVer": True, "podeEditar": True, "meses": serie, "ultimoMes": rotulo(ultimo)}
    if ultimo is None:
        return {**base, "valorUltimoMes": None, "valorMesAnterior": None, "valorAnoAnterior": None,
                "variacaoMesAnterior": None, "variacaoAnoAnterior": None, "media3Meses": None, "media12Meses": None,
                "porContrato": []}
    atual, anterior, ano = valor(ultimo), valor(mais_meses(ultimo, -1)), valor(mais_meses(ultimo, -12))
    abertura = db().execute(
        select(Faturamento.contrato_id, Contrato.numero, Contrato.produto, Faturamento.valor, Faturamento.origem)
        .outerjoin(Contrato, Contrato.id == Faturamento.contrato_id)
        .where(Faturamento.organizacao_id == o.id, Faturamento.mes == ultimo)
        .order_by(Faturamento.valor.desc(), Faturamento.id)).all()
    return {**base, "valorUltimoMes": atual, "valorMesAnterior": anterior, "valorAnoAnterior": ano,
            "variacaoMesAnterior": variacao(atual, anterior), "variacaoAnoAnterior": variacao(atual, ano),
            "media3Meses": media(3), "media12Meses": media(12),
            # contratoId None = faturamento lançado para o cliente, sem contrato.
            "porContrato": [{"contratoId": cid, "numero": numero, "produto": produto, "valor": v, "origem": origem}
                            for cid, numero, produto, v, origem in abertura]}


# ---------------------------------------------------------------- lançamento


def _linha(organizacao_id: int, contrato_id: int | None, mes: dt.date) -> Faturamento | None:
    do_contrato = Faturamento.contrato_id.is_(None) if contrato_id is None else Faturamento.contrato_id == contrato_id
    return db().execute(select(Faturamento).where(Faturamento.organizacao_id == organizacao_id, do_contrato,
                                                  Faturamento.mes == mes)).scalars().first()


def gravar(o: Organizacao, mes: dt.date, valor: Decimal, contrato_id: int | None, origem: str | None) -> tuple[int, bool]:
    """Grava ou SUBSTITUI o valor do (cliente, contrato, mês). Devolve (id, criou?). Não publica evento:
    quem chama avisa uma vez por cliente e mês (ver `avisar`)."""
    f = _linha(o.id, contrato_id, mes)
    criou = f is None
    if criou:
        f = Faturamento(organizacao_id=o.id, contrato_id=contrato_id, mes=mes)
        db().add(f)
    f.valor, f.origem = valor, origem
    db().flush()
    return f.id, criou


def lancar(organizacao_id: int, r: LancarReq) -> dict:
    """Lançamento/correção à mão de um mês (valor nulo apaga). Devolve a série atualizada do cliente."""
    o = _cliente(organizacao_id)
    if not pode_mexer(o):
        raise NegocioException(403, _SEM_ACESSO)
    mes = ler_mes(exigir(r.mes, "Informe o mês do faturamento."))
    _exigir_nao_futuro(mes, r.mes)
    if r.contrato_id is not None:
        c = db().get(Contrato, r.contrato_id)
        if c is None or c.organizacao_id != o.id:
            raise invalido("Este contrato não é deste cliente.")
    if r.valor is None:
        f = _linha(o.id, r.contrato_id, mes)
        if f is not None:
            db().delete(f)
            db().flush()
    else:
        gravar(o, mes, validar_valor(r.valor), r.contrato_id, ORIGEM_MANUAL)
    avisar(o, mes)
    return da_organizacao(o.id)


def avisar(o: Organizacao, mes: dt.date) -> None:
    """Evento `faturamento.lancado`: um por CLIENTE e mês, com o total do cliente no mês (não um por linha
    da carga, para não inundar o tempo real). O dono é o responsável pelo cliente."""
    total = db().execute(select(func.coalesce(func.sum(Faturamento.valor), 0))
                         .where(Faturamento.organizacao_id == o.id, Faturamento.mes == mes)).scalar_one()
    publicar("faturamento.lancado", {"organizacaoId": o.id, "organizacao": o.nome, "mes": rotulo(mes), "valor": total,
                                     "responsavelId": o.responsavel_id}, responsavel_id=o.responsavel_id)


def juntar_clientes(de: Organizacao, para: Organizacao) -> None:
    """Cadastro duplicado sendo juntado no principal: o faturamento vai junto. Onde os dois têm valor
    "sem contrato" no mesmo mês, soma (as linhas com contrato não colidem: o contrato é de um só)."""
    p = {"de": de.id, "para": para.id}
    db().execute(text(
        "update faturamentos p set valor = p.valor + d.valor from faturamentos d "
        "where d.organizacao_id = :de and p.organizacao_id = :para and d.contrato_id is null "
        "and p.contrato_id is null and d.mes = p.mes"), p)
    db().execute(text(
        "delete from faturamentos d where d.organizacao_id = :de and d.contrato_id is null and exists ("
        "select 1 from faturamentos p where p.organizacao_id = :para and p.contrato_id is null and p.mes = d.mes)"), p)
    db().execute(text("update faturamentos set organizacao_id = :para where organizacao_id = :de"), p)


# ---------------------------------------------------------------- carteira


def resumir_na_carteira(itens: list[dict]) -> None:
    """Acrescenta a cada cliente da página da Carteira `faturamentoMes` (o último mês com dado do cliente),
    `faturamentoUltimoMes`, `faturamentoMesAnterior` e `faturamentoVariacaoPct`, com UMA consulta para a
    página toda. None para quem não tem faturamento ou não pode ver o do cliente."""
    ids = [i["id"] for i in itens]
    ultimos: dict[int, list[tuple[dt.date, Decimal]]] = {}
    if ids:
        # Os dois meses mais recentes com dado de cada cliente (o último e o candidato a "anterior").
        por_mes = (select(Faturamento.organizacao_id.label("oid"), Faturamento.mes.label("mes"),
                          func.sum(Faturamento.valor).label("total"),
                          func.row_number().over(partition_by=Faturamento.organizacao_id,
                                                 order_by=Faturamento.mes.desc()).label("n"))
                   .where(Faturamento.organizacao_id.in_(ids))
                   .group_by(Faturamento.organizacao_id, Faturamento.mes).subquery())
        for oid, mes, total in db().execute(select(por_mes.c.oid, por_mes.c.mes, por_mes.c.total)
                                            .where(por_mes.c.n <= 2).order_by(por_mes.c.oid, por_mes.c.mes.desc())):
            ultimos.setdefault(oid, []).append((mes, total))
    for i in itens:
        responsavel_id = None if i.get("responsavel") is None else i["responsavel"]["id"]
        meses = ultimos.get(i["id"])
        mes = atual = anterior = pct = None
        if meses and permissao.pode_por_responsavel(responsavel_id):
            mes, atual = meses[0]
            if len(meses) > 1:
                # Buraco entre os dois (não faturou no mês imediatamente anterior) = zero.
                anterior = meses[1][1] if meses[1][0] == mais_meses(mes, -1) else Decimal(0)
            v = variacao(atual, anterior)
            pct = None if v is None else v["pct"]
        i["faturamentoMes"], i["faturamentoUltimoMes"] = rotulo(mes), atual
        i["faturamentoMesAnterior"], i["faturamentoVariacaoPct"] = anterior, pct


# ---------------------------------------------------------------- resumo (relatório)


def resumo(mes_txt: str | None = None) -> dict:
    """Totais do mês (contra o mês anterior e o mesmo mês do ano anterior), quantos clientes faturaram e
    as maiores quedas e altas contra o mês anterior, dentro do que quem pede pode ver.
    Sem `mes`: o último mês com faturamento lançado."""
    visivel = Escopo.visivel().filtrar(Organizacao.responsavel_id)
    mes = ler_mes(mes_txt)
    if mes is None:
        mes = db().execute(select(func.max(Faturamento.mes)).join(Organizacao, Organizacao.id == Faturamento.organizacao_id)
                           .where(visivel)).scalar_one() or mes_atual()
    anterior, ano = mais_meses(mes, -1), mais_meses(mes, -12)
    por_cliente: dict[dt.date, dict[int, Decimal]] = {mes: {}, anterior: {}, ano: {}}
    for oid, m, total in db().execute(
            select(Faturamento.organizacao_id, Faturamento.mes, func.sum(Faturamento.valor))
            .join(Organizacao, Organizacao.id == Faturamento.organizacao_id)
            .where(Faturamento.mes.in_([mes, anterior, ano]), visivel)
            .group_by(Faturamento.organizacao_id, Faturamento.mes)):
        por_cliente[m][oid] = total
    do_mes, do_anterior = por_cliente[mes], por_cliente[anterior]
    totais = {m: sum(v.values(), Decimal(0)) for m, v in por_cliente.items()}

    # Quem tinha valor no mês anterior e não aparece no mês caiu para zero (é a queda que mais importa).
    difs = [(do_mes.get(oid, Decimal(0)) - do_anterior.get(oid, Decimal(0)), oid) for oid in do_mes.keys() | do_anterior.keys()]
    quedas = sorted((d, oid) for d, oid in difs if d < 0 and do_anterior.get(oid, Decimal(0)) >= MINIMO_PARA_QUEDA)[:TOPO]
    altas = sorted(((d, oid) for d, oid in difs if d > 0), key=lambda x: (-x[0], x[1]))[:TOPO]
    ids = [oid for _, oid in quedas + altas]
    clientes = {} if not ids else {o.id: o for o in db().execute(
        select(Organizacao).options(joinedload(Organizacao.responsavel)).where(Organizacao.id.in_(ids))).scalars()}

    def item(dif: Decimal, oid: int) -> dict:
        o, atual, antes = clientes[oid], do_mes.get(oid, Decimal(0)), do_anterior.get(oid, Decimal(0))
        return {"organizacaoId": oid, "organizacao": o.nome, "responsavel": ref(o.responsavel), "valor": atual,
                "valorMesAnterior": antes, "variacao": dif, "variacaoPct": variacao(atual, antes)["pct"]}

    return {"mes": rotulo(mes), "mesAnterior": rotulo(anterior), "mesAnoAnterior": rotulo(ano),
            "total": totais[mes], "totalMesAnterior": totais[anterior], "totalAnoAnterior": totais[ano],
            "variacaoMesAnterior": variacao(totais[mes], totais[anterior]),
            "variacaoAnoAnterior": variacao(totais[mes], totais[ano]),
            "clientes": sum(1 for v in do_mes.values() if v > 0),
            "clientesMesAnterior": sum(1 for v in do_anterior.values() if v > 0),
            "minimoParaQueda": MINIMO_PARA_QUEDA,
            "quedas": [item(d, oid) for d, oid in quedas], "altas": [item(d, oid) for d, oid in altas]}
