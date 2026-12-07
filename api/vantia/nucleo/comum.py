"""Pequenas peças usadas por todos os módulos: corpo das requisições, validação, paginação e referências."""
from __future__ import annotations

import datetime as dt
import math
import re
from typing import Any, Callable, Iterable

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import func, select

from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido


class Req(BaseModel):
    """Base do corpo (JSON) das requisições: o JSON vem em camelCase, o Python usa snake_case.

    Declare todos os campos como opcionais (`nome: str | None = None`) e valide com as funções
    abaixo, para a mensagem de erro sair em português e específica, como a tela espera.
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore", str_strip_whitespace=False)

    def informado(self, campo: str) -> bool:
        """O campo veio no JSON? (diferencia "não mandou" de "mandou null")"""
        return campo in self.model_fields_set


def agora() -> dt.datetime:
    """Data e hora local do servidor (TZ=America/Sao_Paulo), sem fuso, como as colunas TIMESTAMP."""
    return dt.datetime.now()


def hoje() -> dt.date:
    return dt.date.today()


# ---------------------------------------------------------------- validação


def texto(s: str | None) -> str | None:
    """Texto opcional: espaços nas pontas removidos; vazio vira None."""
    if s is None:
        return None
    t = s.strip()
    return t or None


def exigir(valor: Any, msg: str) -> Any:
    """Equivale ao @NotBlank/@NotNull: None ou texto em branco é erro 400 com a mensagem."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise invalido(msg)
    return valor


def max_tam(valor: str | None, maximo: int, msg: str) -> str | None:
    if valor is not None and len(valor) > maximo:
        raise invalido(msg)
    return valor


_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+$")


def email_valido(valor: str | None, msg: str = "E-mail inválido.") -> str | None:
    if valor is not None and valor.strip() and not _EMAIL.match(valor.strip()):
        raise invalido(msg)
    return valor


def normalizar_email(email: str | None) -> str | None:
    return None if email is None else email.strip().lower()


def so_digitos(s: str | None) -> str | None:
    if s is None:
        return None
    d = re.sub(r"\D", "", s)
    return d or None


def um_de(valor: str | None, opcoes: Iterable[str], msg: str) -> str | None:
    if valor is not None and valor not in set(opcoes):
        raise invalido(msg)
    return valor


# ---------------------------------------------------------------- paginação

TAMANHO_PAGINA = 50


def like(q: str | None) -> str:
    """Texto de busca para "like": minúsculo, com % nas pontas. Vazio vira "%" (tudo)."""
    if q is None or not q.strip():
        return "%"
    limpo = q.strip().lower().replace("\\", "").replace("%", "").replace("_", "")
    return f"%{limpo}%"


def paginar(consulta, pagina: int | None, mapa: Callable[[Any], Any], *, tamanho: int = TAMANHO_PAGINA, escalar: bool = True) -> dict:
    """Roda a consulta (select já filtrado e ordenado) e devolve {itens, pagina, totalPaginas, total}.

    "pagina" começa em 0. `escalar=True` quando o select é de uma entidade só (select(Lead)).
    """
    p = 0 if pagina is None or pagina < 0 else pagina
    total = db().execute(select(func.count()).select_from(consulta.order_by(None).subquery())).scalar_one()
    res = db().execute(consulta.limit(tamanho).offset(p * tamanho))
    linhas = res.scalars().all() if escalar else res.all()
    return {"itens": [mapa(x) for x in linhas], "pagina": p,
            "totalPaginas": math.ceil(total / tamanho) if total else 0, "total": total}


def pagina_de(itens: list, pagina: int, total: int, tamanho: int = TAMANHO_PAGINA) -> dict:
    return {"itens": itens, "pagina": pagina, "totalPaginas": math.ceil(total / tamanho) if total else 0, "total": total}


# ---------------------------------------------------------------- referências


def ref(o: Any) -> dict | None:
    """Referência curta a outro registro (id + nome), para as respostas da API."""
    return None if o is None else {"id": o.id, "nome": o.nome}


def buscar(modelo, id_: int | None, oque: str | None = None):
    """Carrega pelo id DENTRO da empresa da requisição (o banco filtra). None se não existir.

    Com `oque`, lança 404 "<oque> não encontrado." em vez de devolver None.
    """
    o = db().get(modelo, id_) if id_ is not None else None
    if o is None and oque is not None:
        raise NegocioException.nao_encontrado(oque)
    return o
