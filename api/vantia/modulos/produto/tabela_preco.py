"""Tabelas de preço livres. Todos consultam (e usam na proposta); administrador e gestor montam.
Cada tabela tem até 20 colunas (Texto, R$, Número ou %) e até 2.000 linhas."""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from vantia.modelos import TabelaPreco
from vantia.modulos.comum import referencias as refs
from vantia.nucleo.acesso import VENDEDOR, eu, exigir_gestao
from vantia.nucleo.comum import Req, exigir, max_tam, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido

MAX_COLUNAS = 20
MAX_LINHAS = 2000
MAX_CELULA = 300
TIPOS_COLUNA = ("TEXTO", "MOEDA", "NUMERO", "PERCENTUAL")


class Coluna(Req):
    nome: str | None = None
    tipo: str | None = None


class TabelaReq(Req):
    nome: str | None = None
    descricao: str | None = None
    colunas: list[Coluna | None] | None = None
    # Célula pode chegar como número: vira texto (como o Jackson fazia).
    linhas: list[list[Any] | None] | None = None


def validar(r: TabelaReq) -> None:
    """A validação do corpo que o controller Java fazia (@Valid)."""
    exigir(r.nome, "Dê um nome para a tabela.")
    max_tam(r.nome, 120, "Nome muito longo.")
    max_tam(r.descricao, 1000, "Descrição muito longa.")
    if r.colunas is None or r.linhas is None:
        raise invalido("Dados inválidos.")
    # Tipo de coluna que não existe é corpo malformado.
    if any(c is not None and c.tipo is not None and c.tipo not in TIPOS_COLUNA for c in r.colunas):
        raise invalido("Dados inválidos.")


def _escrever(o) -> str:
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


_NUMERO = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def numero(v: str) -> bool:
    """Aceita "1.234,56", "1234.56", "R$ 99,90", "15%"."""
    s = v.replace("R$", "").replace("%", "").replace(" ", "").strip()
    if not s:
        return False
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return _NUMERO.fullmatch(s) is not None


def _celula(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v).strip()


def _de(t: TabelaPreco) -> dict:
    try:
        colunas = json.loads(t.colunas)
        linhas = json.loads(t.linhas)
    except ValueError as e:
        raise RuntimeError(f"Tabela de preço {t.id} com JSON inválido") from e
    return {"id": t.id, "nome": t.nome, "descricao": t.descricao, "colunas": colunas, "linhas": linhas,
            "atualizadoPor": ref(t.atualizado_por), "atualizadoEm": t.atualizado_em, "podeEditar": eu().papel != VENDEDOR}


def _buscar(id_: int | None) -> TabelaPreco:
    t = None if id_ is None else db().get(TabelaPreco, id_)
    if t is None or not t.ativo:
        raise NegocioException.nao_encontrado("Tabela de preço")
    return t


def listar() -> list[dict]:
    tabelas = db().execute(select(TabelaPreco).options(joinedload(TabelaPreco.atualizado_por))
                           .where(TabelaPreco.ativo.is_(True)).order_by(func.lower(TabelaPreco.nome))).scalars()
    lista = []
    for t in tabelas:
        d = _de(t)
        lista.append({"id": t.id, "nome": t.nome, "descricao": t.descricao, "colunas": [c["nome"] for c in d["colunas"]],
                      "linhas": len(d["linhas"]), "atualizadoPor": d["atualizadoPor"], "atualizadoEm": t.atualizado_em})
    return lista


def detalhe(id_: int) -> dict:
    return _de(_buscar(id_))


def criar(r: TabelaReq) -> dict:
    exigir_gestao()
    t = TabelaPreco(nome=r.nome.strip())
    _preencher(t, r)
    db().add(t)
    db().flush()
    return _de(t)


def atualizar(id_: int, r: TabelaReq) -> dict:
    exigir_gestao()
    t = _buscar(id_)
    t.nome = r.nome.strip()
    _preencher(t, r)
    db().flush()
    return _de(t)


def duplicar(id_: int) -> dict:
    exigir_gestao()
    o = _buscar(id_)
    t = TabelaPreco(nome=("Cópia de " + o.nome)[:120])
    t.descricao = o.descricao
    t.colunas = o.colunas
    t.linhas = o.linhas
    t.atualizado_por = refs.eu_usuario()
    db().add(t)
    db().flush()
    return _de(t)


def excluir(id_: int) -> None:
    exigir_gestao()
    _buscar(id_).ativo = False


def _preencher(t: TabelaPreco, r: TabelaReq) -> None:
    if not r.colunas:
        raise invalido("A tabela precisa de pelo menos uma coluna.")
    if len(r.colunas) > MAX_COLUNAS:
        raise invalido(f"No máximo {MAX_COLUNAS} colunas.")
    if len(r.linhas) > MAX_LINHAS:
        raise invalido(f"No máximo {MAX_LINHAS} linhas por tabela.")
    nomes: set[str] = set()
    colunas: list[dict] = []
    for c in r.colunas:
        if c is None or c.nome is None or not c.nome.strip() or c.tipo is None:
            raise invalido("Toda coluna precisa de nome e tipo.")
        nome = c.nome.strip()
        if len(nome) > 60:
            raise invalido(f"Nome de coluna muito longo: {nome[:20]}…")
        if nome.lower() in nomes:
            raise invalido(f"Coluna repetida: {nome}")
        nomes.add(nome.lower())
        colunas.append({"nome": nome, "tipo": c.tipo})
    linhas: list[list[str]] = []
    for n, linha in enumerate(r.linhas, start=1):
        if linha is None:
            continue
        celulas = []
        vazia = True
        for i, coluna in enumerate(colunas):
            v = _celula(linha[i]) if i < len(linha) else ""
            if len(v) > MAX_CELULA:
                raise invalido(f"Linha {n}: texto muito longo na coluna {coluna['nome']}.")
            if v:
                vazia = False
                if coluna["tipo"] != "TEXTO" and not numero(v):
                    raise invalido(f'Linha {n}, coluna {coluna["nome"]}: "{v}" não é um número.')
            celulas.append(v)
        if not vazia:
            linhas.append(celulas)
    t.descricao = texto(r.descricao)
    t.colunas = _escrever(colunas)
    t.linhas = _escrever(linhas)
    if len(t.linhas) > 1_000_000:
        raise invalido("Tabela grande demais. Divida em duas.")
    t.atualizado_por = refs.eu_usuario()
