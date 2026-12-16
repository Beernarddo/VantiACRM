"""BI: a pessoa cruza os dados do CRM como numa tabela dinâmica (linhas, colunas, valores, filtros),
salva a análise, manda para o chat da equipe e baixa em Excel.

Quem abre uma análise (a própria ou uma compartilhada) sempre vê os números DELA: a consulta roda de
novo com o escopo de quem está olhando (vendedor = o que é dele; gestor = a equipe; administrador = tudo).
O que a tela manda são só chaves do catálogo (ver fontes.py).
"""
from __future__ import annotations

import datetime as dt
import io
import json
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, literal_column, select, text

from vantia.modulos.bi import fontes
from vantia.modulos.bi.fontes import DATA, NUMERO, TEXTO, Campo, Fonte
from vantia.modulos.plano import servico as planos
from vantia.modulos.plano.modulo import Modulo
from vantia.nucleo.acesso import ADMIN, Escopo, eu
from vantia.nucleo.comum import Req, agora
from vantia.nucleo.db import db
from pydantic import ValidationError

from vantia.nucleo.erros import NegocioException, invalido

MAX_GRUPOS = 5000
MAX_LINHAS, MAX_COLUNAS, MAX_VALORES, MAX_FILTROS = 3, 2, 6, 12
SEM_VALOR = "(sem valor)"
_NOME_AGG = {"soma": "Soma de", "media": "Média de", "min": "Menor", "max": "Maior", "contagem": "Quantidade com", "distintos": "Distintos de"}
_NOME_GRAO = {"dia": "dia", "mes": "mês", "trimestre": "trimestre", "ano": "ano"}


class ValorReq(Req):
    campo: str | None = None
    agg: str | None = None


class FiltroReq(Req):
    campo: str | None = None
    valores: list[str | None] | None = None
    de: dt.date | None = None
    ate: dt.date | None = None
    min: float | None = None
    max: float | None = None


class ConsultaReq(Req):
    fonte: str | None = None
    linhas: list[str] | None = None
    colunas: list[str] | None = None
    valores: list[ValorReq] | None = None
    filtros: list[FiltroReq] | None = None
    nome: str | None = None  # só para o nome do arquivo na exportação


class AnaliseReq(Req):
    nome: str | None = None
    config: dict | None = None


class CompartilharReq(Req):
    pessoas: list[int] | None = None
    grupos: list[int] | None = None


@dataclass(frozen=True)
class _Dim:
    chave: str
    nome: str
    expr: object
    campo: Campo


@dataclass(frozen=True)
class _Med:
    chave: str
    nome: str
    expr: object
    formato: str


# ---------------------------------------------------------------- catálogo


def _tem_modulo(chave: str | None) -> bool:
    return chave is None or planos.liberado(eu().empresa_id).tem(Modulo.da_chave(chave))


def catalogo() -> list[dict]:
    """Fontes que o plano da empresa libera, com os campos de cada uma."""
    return [{"chave": f.chave, "nome": f.nome,
             "campos": [{"chave": c.chave, "nome": c.nome, "tipo": c.tipo, "formato": c.formato, "rotulos": c.rotulos or None}
                        for c in f.campos]}
            for f in fontes.FONTES if _tem_modulo(f.modulo)]


def _fonte(chave: str | None) -> Fonte:
    f = fontes.fonte(chave)
    if f is None:
        raise invalido("Escolha de onde vêm os dados.")
    if not _tem_modulo(f.modulo):
        raise NegocioException(403, f"O plano da sua empresa não inclui os dados de {f.nome}.")
    return f


# ---------------------------------------------------------------- consulta


def _dim(f: Fonte, chave: str) -> _Dim:
    base, _, grao = str(chave or "").partition("@")
    c = f.campo(base)
    if c is None or c.tipo == NUMERO:
        raise invalido(f"Campo \"{base}\" não pode ser usado para agrupar.")
    if c.tipo == DATA:
        grao = grao or "mes"
        if grao not in fontes.GRAOS:
            raise invalido("Agrupe a data por dia, mês, trimestre ou ano.")
        return _Dim(f"{base}@{grao}", f"{c.nome} ({_NOME_GRAO[grao]})", func.to_char(c.expr, fontes.GRAOS[grao]), c)
    if grao:
        raise invalido(f"O campo \"{c.nome}\" não é uma data.")
    return _Dim(base, c.nome, c.expr, c)


def _med(f: Fonte, v: ValorReq) -> _Med:
    agg = (v.agg or "").strip() or "contagem"
    if (v.campo or "*") == "*":
        return _Med("*:contagem", "Registros", func.count(), "numero")
    c = f.campo(v.campo)
    if c is None:
        raise invalido(f"Campo \"{v.campo}\" não existe nestes dados.")
    if agg == "distintos":
        expr = func.count(func.distinct(c.expr))
    elif agg == "contagem":
        expr = func.count(c.expr)
    elif c.tipo != NUMERO or agg not in fontes.AGREGACOES:
        raise invalido(f"\"{c.nome}\" só pode ser contado.")
    else:
        expr = {"soma": func.sum, "media": func.avg, "min": func.min, "max": func.max}[agg](c.expr)
    formato = "moeda" if c.formato == "moeda" and agg in ("soma", "media", "min", "max") else "numero"
    return _Med(f"{c.chave}:{agg}", f"{_NOME_AGG[agg]} {c.nome}", expr, formato)


def _filtro(f: Fonte, x: FiltroReq) -> list:
    c = f.campo(x.campo)
    if c is None:
        raise invalido(f"Filtro por \"{x.campo}\": campo não existe nestes dados.")
    conds = []
    if c.tipo == TEXTO:
        valores = list(x.valores or [])
        if valores:
            texto_ = [v for v in valores if v is not None][:500]
            partes = [c.expr.in_(texto_)] if texto_ else []
            if None in valores:
                partes.append(c.expr.is_(None))
            conds.append(partes[0] if len(partes) == 1 else partes[0] | partes[1])
    elif c.tipo == DATA:
        if x.de is not None:
            conds.append(c.expr >= x.de)
        if x.ate is not None:
            conds.append(c.expr < x.ate + dt.timedelta(days=1))
    else:
        if x.min is not None:
            conds.append(c.expr >= x.min)
        if x.max is not None:
            conds.append(c.expr <= x.max)
    return conds


def _num(v):
    if v is None:
        return None
    if isinstance(v, Decimal):
        v = float(v)
    return round(v, 2) if isinstance(v, float) else v


def _rodar(f: Fonte, dims: list[_Dim], meds: list[_Med], conds: list, limite: int) -> list[list]:
    q = (select(*[d.expr.label(f"d{i}") for i, d in enumerate(dims)], *[m.expr.label(f"m{i}") for i, m in enumerate(meds)])
         .select_from(f.de).where(*conds, Escopo.visivel().filtrar(f.escopo)))
    if dims:
        # Pela posição: a mesma expressão com parâmetro (to_char, nullif) não é "igual" para o GROUP BY.
        pos = [literal_column(str(i + 1)) for i in range(len(dims))]
        q = q.group_by(*pos).order_by(*pos).limit(limite)
    n = len(dims)
    return [[*r[:n], *[_num(v) for v in r[n:]]] for r in db().execute(q).all()]


def consultar(req: ConsultaReq) -> dict:
    f = _fonte(req.fonte)
    linhas, colunas = list(req.linhas or []), list(req.colunas or [])
    if len(linhas) > MAX_LINHAS or len(colunas) > MAX_COLUNAS:
        raise invalido(f"Use até {MAX_LINHAS} campos em linhas e {MAX_COLUNAS} em colunas.")
    if len(set(linhas + colunas)) != len(linhas + colunas):
        raise invalido("O mesmo campo está duas vezes em linhas/colunas.")
    d_lin, d_col = [_dim(f, k) for k in linhas], [_dim(f, k) for k in colunas]
    meds = [_med(f, v) for v in (req.valores or [])][:MAX_VALORES] or [_med(f, ValorReq())]
    if len({m.chave for m in meds}) != len(meds):
        raise invalido("O mesmo valor está duas vezes.")
    conds = [c for x in (req.filtros or [])[:MAX_FILTROS] for c in _filtro(f, x)]

    dims = d_lin + d_col
    corpo = _rodar(f, dims, meds, conds, MAX_GRUPOS + 1) if dims else []
    cortado = len(corpo) > MAX_GRUPOS
    return {
        "fonte": f.chave, "fonteNome": f.nome,
        "dimensoes": [{"chave": d.chave, "nome": d.nome, "tipo": d.campo.tipo, "rotulos": d.campo.rotulos or None} for d in dims],
        "nLinhas": len(d_lin), "nColunas": len(d_col),
        "medidas": [{"chave": m.chave, "nome": m.nome, "formato": m.formato} for m in meds],
        "linhas": corpo[:MAX_GRUPOS], "cortado": cortado,
        # Totais vêm do banco (média de médias estaria errada se fosse somada na tela).
        "totaisLinhas": _rodar(f, d_lin, meds, conds, MAX_GRUPOS) if d_lin and d_col else [],
        "totaisColunas": _rodar(f, d_col, meds, conds, MAX_GRUPOS) if d_col else [],
        "geral": _rodar(f, [], meds, conds, 1)[0],
    }


def valores(fonte_: str | None, campo: str | None) -> list[dict]:
    """Valores de um campo de texto, do mais comum para o menos (para montar o filtro)."""
    f = _fonte(fonte_)
    c = f.campo(campo)
    if c is None or c.tipo != TEXTO:
        raise invalido("Este campo não tem lista de valores.")
    q = (select(c.expr.label("v"), func.count().label("n")).select_from(f.de).where(Escopo.visivel().filtrar(f.escopo))
         .group_by(literal_column("1")).order_by(literal_column("2").desc(), literal_column("1")).limit(300))
    return [{"valor": v, "nome": SEM_VALOR if v is None else c.rotulos.get(v, v), "quantidade": n} for v, n in db().execute(q).all()]


# ---------------------------------------------------------------- Excel


def _rotulo(d: dict, v) -> str:
    return SEM_VALOR if v is None else (d.get("rotulos") or {}).get(v, v)


def excel(req: ConsultaReq) -> tuple[str, bytes]:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    r = consultar(req)
    dims, meds, nl = r["dimensoes"], r["medidas"], r["nLinhas"]
    nc, nm = r["nColunas"], len(r["medidas"])
    wb = Workbook()
    ws = wb.active
    ws.title = "Análise"
    negrito, fundo = Font(bold=True), PatternFill("solid", fgColor="E9EDF1")
    fmt = {"moeda": 'R$ #,##0.00', "numero": '#,##0.##'}

    def cabecalho(celulas: list[str]):
        ws.append(celulas)
        for c in ws[ws.max_row]:
            c.font, c.fill, c.alignment = negrito, fundo, Alignment(wrap_text=True, vertical="center")

    def formatar(linha: int, de: int, medidas_: list[dict]):
        for i, m in enumerate(medidas_):
            ws.cell(row=linha, column=de + i).number_format = fmt[m["formato"]]

    if not nc:
        cabecalho([d["nome"] for d in dims] + [m["nome"] for m in meds])
        for x in r["linhas"]:
            ws.append([_rotulo(d, x[i]) for i, d in enumerate(dims)] + x[nl:])
            formatar(ws.max_row, nl + 1, meds)
        ws.append((["Total"] + [""] * (nl - 1) if nl else []) + r["geral"])
        formatar(ws.max_row, nl + 1, meds)
        for c in ws[ws.max_row]:
            c.font = negrito
    else:
        chaves_col = [tuple(t[:nc]) for t in r["totaisColunas"]]
        nome_col = lambda k: " · ".join(_rotulo(dims[nl + i], v) for i, v in enumerate(k))  # noqa: E731
        medidas_rep = [m for _ in range(len(chaves_col) + 1) for m in meds]
        cabecalho([d["nome"] for d in dims[:nl]] + [f"{nome_col(k)} · {m['nome']}" if nm > 1 else nome_col(k)
                                                    for k in chaves_col for m in meds]
                  + [f"Total · {m['nome']}" if nm > 1 else "Total" for m in meds])
        celulas = {(tuple(x[:nl]), tuple(x[nl:nl + nc])): x[nl + nc:] for x in r["linhas"]}
        tot_lin = {tuple(t[:nl]): t[nl:] for t in r["totaisLinhas"]} if nl else {(): r["geral"]}
        for k_lin in sorted(tot_lin, key=lambda k: tuple("" if v is None else str(v) for v in k)):
            linha = [_rotulo(dims[i], v) for i, v in enumerate(k_lin)]
            for k in chaves_col:
                linha += celulas.get((k_lin, k), [None] * nm)
            ws.append(linha + tot_lin[k_lin])
            formatar(ws.max_row, nl + 1, medidas_rep)
        if nl:
            ws.append(["Total"] + [""] * (nl - 1) + [v for t in r["totaisColunas"] for v in t[nc:]] + r["geral"])
            formatar(ws.max_row, nl + 1, medidas_rep)
            for c in ws[ws.max_row]:
                c.font = negrito
    ws.freeze_panes = ws.cell(row=2, column=max(nl, 1) + 1 if nc else 1)
    for i in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(i)].width = 26 if i <= nl else 18
    saida = io.BytesIO()
    wb.save(saida)
    base = "".join(ch if ch.isalnum() or ch in " -_" else "" for ch in (req.nome or "")).strip()[:60] or "analise"
    return f"{base}.xlsx", saida.getvalue()


# ---------------------------------------------------------------- análises salvas


def _dto(x) -> dict:
    return {"id": x["id"], "nome": x["nome"], "config": json.loads(x["config"]), "compartilhada": x["compartilhada"],
            "minha": x["criado_por_id"] == eu().id, "autor": x["autor"], "atualizadoEm": x["atualizado_em"]}


_SELECT = ("select a.*, u.nome as autor from bi_analises a left join usuarios u on u.id = a.criado_por_id "
           "where (a.criado_por_id = :eu or a.compartilhada = true)")


def analises() -> list[dict]:
    """As minhas e as que alguém da empresa compartilhou."""
    linhas = db().execute(text(_SELECT + " order by lower(a.nome), a.id"), {"eu": eu().id}).mappings().all()
    return [{k: v for k, v in _dto(x).items() if k != "config"} for x in linhas]


def _uma(id_: int):
    x = db().execute(text(_SELECT + " and a.id = :i"), {"eu": eu().id, "i": id_}).mappings().first()
    if x is None:
        raise NegocioException.nao_encontrado("Análise")
    return x


def analise(id_: int) -> dict:
    return _dto(_uma(id_))


def _validar(r: AnaliseReq) -> tuple[str, str]:
    nome = (r.nome or "").strip()
    if not nome:
        raise invalido("Dê um nome para a análise.")
    if len(nome) > 120:
        raise invalido("Nome muito longo (máximo 120 caracteres).")
    cfg = r.config if isinstance(r.config, dict) else {}
    # Confere que a análise roda: campo fora do catálogo não é gravado.
    try:
        consultar(ConsultaReq(**{k: cfg.get(k) for k in ("fonte", "linhas", "colunas", "valores", "filtros")}))
    except ValidationError:
        raise invalido("Esta análise está com a configuração inválida. Monte de novo e salve.") from None
    bruto = json.dumps(cfg, ensure_ascii=False)
    if len(bruto) > 20000:
        raise invalido("Análise grande demais para salvar. Tire alguns filtros.")
    return nome, bruto


def criar(r: AnaliseReq) -> dict:
    nome, cfg = _validar(r)
    u = eu()
    id_ = db().execute(text(
        "insert into bi_analises (empresa_id, nome, config, criado_por_id, compartilhada, criado_em, atualizado_em) "
        "values (:e, :n, :c, :u, false, :a, :a) returning id"), {"e": u.empresa_id, "n": nome, "c": cfg, "u": u.id, "a": agora()}).scalar_one()
    return analise(id_)


def _minha(id_: int):
    x = _uma(id_)
    if x["criado_por_id"] != eu().id and eu().papel != ADMIN:
        raise NegocioException(403, "Só quem criou a análise (ou o administrador) pode alterar. Use \"Salvar como\" para ter a sua.")
    return x


def editar(id_: int, r: AnaliseReq) -> dict:
    _minha(id_)
    nome, cfg = _validar(r)
    db().execute(text("update bi_analises set nome = :n, config = :c, atualizado_em = :a where id = :i"),
                 {"n": nome, "c": cfg, "a": agora(), "i": id_})
    return analise(id_)


def excluir(id_: int) -> None:
    _minha(id_)
    db().execute(text("delete from bi_analises where id = :i"), {"i": id_})


def compartilhar(id_: int, r: CompartilharReq) -> dict:
    """Manda a análise para pessoas e grupos do chat da equipe. Quem recebe abre a análise ao vivo e
    vê os dados que o papel dela permite."""
    from vantia.modulos.chat import servico as chat

    x = _minha(id_)
    if not _tem_modulo("chat"):
        raise NegocioException(403, "O plano da sua empresa não inclui o chat da equipe.")
    pessoas, grupos = list(dict.fromkeys(r.pessoas or [])), list(dict.fromkeys(r.grupos or []))
    if not pessoas and not grupos:
        raise invalido("Escolha para quem mandar.")
    if len(pessoas) + len(grupos) > 30:
        raise invalido("Mande para até 30 conversas por vez.")
    db().execute(text("update bi_analises set compartilhada = true where id = :i"), {"i": id_})
    texto_ = f"📊 Análise do BI: {x['nome']}\n#/bi/{id_}"
    for p in pessoas:
        chat.enviar_pessoa(p, texto_)
    for g in grupos:
        chat.enviar_grupo(g, texto_)
    return {"enviadas": len(pessoas) + len(grupos)}
