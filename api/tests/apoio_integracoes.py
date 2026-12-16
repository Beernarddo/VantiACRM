"""Apoio dos testes do grupo integrações (chaves de API, lojas, automações)."""
from __future__ import annotations

import pytest
from sqlalchemy import text

from vantia.nucleo.db import como_sistema


def precisa_de(cliente, *prefixos: str) -> None:
    """Pula o teste quando as rotas de outro grupo não estão carregadas (VANTIA_SO_MODULOS)."""
    caminhos = [getattr(r, "path", "") for r in cliente.app.routes]
    for p in prefixos:
        if not any(c.startswith(p) for c in caminhos):
            pytest.skip(f"módulo de {p} não carregado")


def nova_chave(conta, nome: str = "Meu outro CRM") -> str:
    """Cria uma chave de API (pelo administrador: a sessão de suporte não cria chave) e devolve o segredo."""
    r = conta.post("/api/chaves", {"nome": nome})
    assert r.status_code == 201, r.text
    return r.json()["segredo"]


class ComChave:
    """Chamadas à API de integração com a chave no cabeçalho X-Api-Key."""

    def __init__(self, cliente, chave: str):
        self.c, self.h = cliente, {"X-Api-Key": chave}

    def get(self, url):
        return self.c.get(url, headers=self.h)

    def post(self, url, corpo):
        return self.c.post(url, headers=self.h, json=corpo)


def importar(quem, url: str, conteudo: bytes, nome: str = "planilha.csv"):
    return quem.c.post(url, headers=quem.h, files={"arquivo": (nome, conteudo, "text/csv")})


def contar(sql: str, **p) -> int:
    with como_sistema() as s:
        return s.execute(text(sql), p).scalar_one()


def tarefas(usuario_id: int) -> int:
    return contar("select count(*) from atividades where responsavel_id = :u", u=usuario_id)


def eventos(empresa_id: int, tipo: str) -> list[dict]:
    with como_sistema() as s:
        return [r[0] for r in s.execute(text("select dados from eventos where empresa_id = :e and tipo = :t order by id"),
                                        {"e": empresa_id, "t": tipo})]
