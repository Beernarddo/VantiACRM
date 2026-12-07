"""Campos da oportunidade que podem ser exigidos numa etapa do funil ou disparar uma automação
("quando preencher X"). Chaves fixas (valor, organizacao...) e "c{id}" para campos personalizados.

A lista FIXOS tem uma cópia em funil.servico (o funil não pode depender deste módulo): mantenha as duas iguais.
"""
from __future__ import annotations

from typing import Iterable

from sqlalchemy import func, select

from vantia.modelos import CampoPersonalizadoEntidade, ItemOportunidade, Oportunidade
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum.extras import extras_ler
from vantia.nucleo.db import db

FIXOS = {"valor": "Valor", "organizacao": "Empresa", "contato": "Contato",
         "previsaoFechamento": "Previsão de fechamento", "produto": "Produto", "itens": "Itens da proposta"}


def disponiveis() -> list[dict]:
    """Todos os campos que podem ser usados nas regras, com o nome para mostrar."""
    lista = [{"chave": k, "nome": v} for k, v in FIXOS.items()]
    lista += [{"chave": f"c{c['id']}", "nome": c["nome"]} for c in campos.listar(CampoPersonalizadoEntidade.OPORTUNIDADE)]
    return lista


def nomes() -> dict[str, str]:
    return {c["chave"]: c["nome"] for c in disponiveis()}


def existe(chave: str | None) -> bool:
    return chave is not None and chave in nomes()


def _como_texto(v) -> str:
    # O texto como o JSON o escreveria: "não" marcado (false) conta como vazio.
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def preenchido(o: Oportunidade, chave: str) -> bool:
    if chave == "valor":
        return o.valor is not None and o.valor > 0
    if chave == "organizacao":
        return o.organizacao is not None
    if chave == "contato":
        return o.contato is not None
    if chave == "previsaoFechamento":
        return o.previsao_fechamento is not None
    if chave == "produto":
        return o.produto is not None and bool(o.produto.strip())
    if chave == "itens":
        return o.id is not None and db().execute(
            select(func.count()).select_from(ItemOportunidade).where(ItemOportunidade.oportunidade_id == o.id)).scalar_one() > 0
    if not chave.startswith("c"):
        return False
    v = extras_ler(o.extras).get(chave[1:])
    return v is not None and bool(_como_texto(v).strip()) and _como_texto(v) != "false"


def preenchidos(o: Oportunidade) -> set[str]:
    """Chaves preenchidas agora (para descobrir o que passou a ficar preenchido numa edição)."""
    return {k for k in nomes() if preenchido(o, k)}


def faltando(o: Oportunidade, exigidos: Iterable[str]) -> list[str]:
    """Nomes dos campos exigidos que estão vazios. Chaves que não existem mais são ignoradas."""
    n = nomes()
    return [n[k] for k in exigidos if k in n and not preenchido(o, k)]
