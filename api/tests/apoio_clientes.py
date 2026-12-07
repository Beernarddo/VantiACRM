"""Apoio dos testes do grupo "clientes" (organizações, contatos, relacionamento, leads, rodízio)."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from vantia.nucleo.db import transacao


def criado(r) -> int:
    """Id do registro criado (confere o 201)."""
    assert r.status_code == 201, r.text
    return r.json()["id"]


def precisa_rota(conta, prefixo: str) -> None:
    """Pula o teste quando o módulo de outro grupo (ex.: /api/oportunidades) não está carregado nesta rodada."""
    if not any(getattr(rota, "path", "").startswith(prefixo) for rota in conta.c.app.routes):
        pytest.skip(f"módulo de {prefixo} não carregado")


def rel(tipo: str, descricao: str, data=None) -> dict:
    return {"tipo": tipo, "descricao": descricao, "data": None if data is None else data.isoformat()}


def nomes(r) -> list[str]:
    return [i["nome"] for i in r.json()["itens"]]


def eventos(conta, prefixo: str) -> list[tuple]:
    """(tipo, dados, responsavel_id) dos eventos da conta cujo tipo começa com o prefixo, em ordem."""
    with transacao(conta.empresa_id) as s:
        return [tuple(l) for l in s.execute(text(
            "select tipo, dados, responsavel_id from eventos where tipo like :p order by id"), {"p": prefixo + "%"})]
