"""Utilitários dos testes do grupo de vendas: dados de outros grupos criados direto pelo modelo
(para os testes não dependerem dos módulos de organizações e contatos) e SQL de ajuste de datas."""
from __future__ import annotations

from sqlalchemy import text

from vantia.modelos import Contato, Organizacao
from vantia.nucleo.db import transacao


def organizacao(conta, nome: str, **campos) -> int:
    with transacao(conta.empresa_id) as s:
        o = Organizacao(nome=nome, **campos)
        s.add(o)
        s.flush()
        return o.id


def contato(conta, nome: str, organizacao_id: int | None = None, **campos) -> int:
    with transacao(conta.empresa_id) as s:
        c = Contato(nome=nome, organizacao_id=organizacao_id, **campos)
        s.add(c)
        s.flush()
        return c.id


def sql(conta, comando: str, **params):
    """Roda um comando na empresa da conta (o que o JdbcTemplate fazia nos testes Java)."""
    with transacao(conta.empresa_id) as s:
        r = s.execute(text(comando), params)
        return r.mappings().all() if r.returns_rows else None


def por_no_time(conta, gestor, membro) -> None:
    sql(conta, "update usuarios set gestor_id = :g where id = :i", g=gestor.id, i=membro.id)


def etapas(p) -> list[int]:
    return [e["id"] for e in p.get("/api/funil/etapas").json()]


def nova_op(p, titulo: str, **campos) -> int:
    r = p.post("/api/oportunidades", {"titulo": titulo, **campos})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def eventos(conta, tipo: str) -> list[dict]:
    return [dict(l) for l in sql(conta, "select tipo, dados, responsavel_id from eventos where tipo like :t order by id", t=tipo)]
