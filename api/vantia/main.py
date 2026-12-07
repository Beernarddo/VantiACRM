"""Monta a API: inclui as rotas de todos os módulos, o WebSocket e o tratamento de erros.

Cada módulo em vantia/modulos/<nome>/rotas.py declara um ou mais `Rotas(...)`; aqui todos são
achados e incluídos sozinhos (não é preciso registrar módulo novo em lugar nenhum).
"""
from __future__ import annotations

import asyncio
import importlib
import logging
import os
import pkgutil
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

import vantia.modelos  # noqa: F401  configura todos os mapeamentos
import vantia.modulos as _modulos
from vantia import tempo_real
from vantia.config import config
from vantia.nucleo import erros
from vantia.nucleo.db import engine
from vantia.nucleo.rotas import Rotas

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
log = logging.getLogger("vantia")

DESCRICAO = """
API do Vantia CRM.

**Integração com outros sistemas**

- Entrada de dados: `POST /api/integracao/v1/leads` e `/oportunidades` (cria ou atualiza pelo `codigoExterno`).
- Saída em tempo real: WebSocket em `/ws`, webhooks (cadastro em `/api/webhooks`) e consulta em
  `GET /api/integracao/v1/eventos?desde=`.
- Autenticação de integração: cabeçalho `X-Api-Key: vtk_...` (chave criada em Configurações > Integrações).
  Chave de API só abre `/api/integracao/**` e o WebSocket.
- Erros sempre no formato `{"erro": "mensagem"}`.
"""


@asynccontextmanager
async def _vida(app: FastAPI):
    for nome in _inicializadores:
        try:
            nome()
        except Exception:  # noqa: BLE001
            log.exception("Inicialização %s falhou", getattr(nome, "__module__", nome))
    tarefa = asyncio.create_task(tempo_real.ouvir_banco())
    yield
    tarefa.cancel()


_inicializadores: list = []


def criar_app() -> FastAPI:
    c = config()
    app = FastAPI(title="Vantia CRM", version="1.0.0", description=DESCRICAO, lifespan=_vida,
                  docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    erros.registrar(app)
    origens = [o.strip() for o in c.cors_origens.split(",") if o.strip()]
    if origens:
        app.add_middleware(CORSMiddleware, allow_origins=origens, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def _cabecalhos(req, chamar):
        resp = await chamar(req)
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        if req.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    @app.get("/api/saude", include_in_schema=False)
    def saude():
        with engine().connect() as con:
            con.execute(text("select 1"))
        return {"status": "UP", "tempoReal": tempo_real.conectados()}

    # Rotas de todos os módulos. Um módulo com erro de importação derruba a subida de propósito:
    # melhor não subir do que subir faltando rota.
    # VANTIA_SO_MODULOS=auth,usuario (só para testes de um módulo enquanto outros estão em obra).
    so = {m.strip() for m in os.environ.get("VANTIA_SO_MODULOS", "").split(",") if m.strip()}
    for info in pkgutil.iter_modules(_modulos.__path__):
        if so and info.name not in so:
            continue
        try:
            mod = importlib.import_module(f"vantia.modulos.{info.name}.rotas")
        except ModuleNotFoundError as e:
            if e.name == f"vantia.modulos.{info.name}.rotas":
                continue  # módulo só de serviço, sem rotas
            raise
        for v in vars(mod).values():
            if isinstance(v, Rotas):
                app.include_router(v.router)
        # Um módulo pode ter `def ao_subir()` no rotas.py (ex.: registrar a trava de planos).
        if callable(getattr(mod, "ao_subir", None)):
            _inicializadores.append(mod.ao_subir)
    app.include_router(tempo_real.router)
    return app


app = criar_app()
