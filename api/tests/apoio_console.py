"""Apoio dos testes do Console Vantia: o operador de teste (criado como na subida, pela lista de
administradores da plataforma) e o login dele com a verificação em duas etapas.

    from apoio_console import console
    op = console(cliente)              # operador logado
    op.get("/api/console/contas")
"""
from __future__ import annotations

import os

from vantia.config import config
from vantia.modulos.console import operadores
from vantia.nucleo import seguranca

OPERADOR = "vantia-staff@teste.com"
SENHA_OPERADOR = "senhaForte123"

# Antes da API subir: sem senha inicial, a subida criaria o operador com uma provisória aleatória.
os.environ.setdefault("VANTIA_CONSOLE_SENHA_INICIAL", SENHA_OPERADOR)

# O segredo do app autenticador do operador de teste (definido no primeiro login da rodada).
_segredo: str | None = None


class Operador:
    """Alguém da equipe Vantia logado no Console."""

    def __init__(self, cliente, token: str):
        self.c, self.token = cliente, token

    @property
    def h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, url, **kw):
        return self.c.get(url, headers=self.h, **kw)

    def post(self, url, json=None, **kw):
        return self.c.post(url, headers=self.h, json={} if json is None else json, **kw)

    def put(self, url, json=None, **kw):
        return self.c.put(url, headers=self.h, json=json, **kw)


def garantir_operador() -> None:
    """O mesmo que a subida faz (console.rotas.ao_subir), com a lista e a senha inicial do perfil de teste."""
    c = config()
    if OPERADOR not in c.plataforma_admins:
        c.plataforma_admins = ",".join(x for x in (c.plataforma_admins, OPERADOR) if x)
    os.environ["VANTIA_CONSOLE_SENHA_INICIAL"] = SENHA_OPERADOR
    operadores.criar_iniciais()


def entrar_no_console(cliente, email: str, senha: str, segredo: str | None = None) -> tuple[str, str]:
    """Login completo (senha + código). Devolve (token, segredo do app autenticador)."""
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": senha})
    assert e.status_code == 200, e.text
    e = e.json()
    if e["configurar"] is not None:
        segredo = e["segredo"]
        r = cliente.post("/api/console/publico/configurar-2fa",
                         json={"desafio": e["configurar"], "codigo": seguranca.totp_agora(segredo)})
    else:
        r = cliente.post("/api/console/publico/codigo", json={"desafio": e["desafio"], "codigo": seguranca.totp_agora(segredo)})
    assert r.status_code == 200, r.text
    return r.json()["token"], segredo


def console(cliente) -> Operador:
    global _segredo
    garantir_operador()
    token, _segredo = entrar_no_console(cliente, OPERADOR, SENHA_OPERADOR, _segredo)
    return Operador(cliente, token)
