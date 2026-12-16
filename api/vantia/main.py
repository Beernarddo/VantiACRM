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
from starlette.responses import JSONResponse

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
    # A documentação (o mapa de todas as rotas, inclusive as do Console) fica fechada: VANTIA_DOCS=1 abre.
    app = FastAPI(title="Vantia CRM", version="1.0.0", description=DESCRICAO, lifespan=_vida,
                  docs_url="/api/docs" if c.docs_abertos else None, redoc_url=None,
                  openapi_url="/api/openapi.json" if c.docs_abertos else None)
    erros.registrar(app)
    # Outros sites só chamam a API se estiverem na lista (endereço completo, https://...). "*" não é
    # aceito: liberaria qualquer site. A sessão vai no cabeçalho Authorization (não em cookie), por
    # isso allow_credentials fica desligado.
    origens = [o.strip().rstrip("/") for o in c.cors_origens.split(",") if o.strip()]
    recusadas = [o for o in origens if "*" in o or not o.startswith(("https://", "http://"))]
    if recusadas:
        raise RuntimeError(f"VANTIA_CORS_ORIGENS: use endereços completos (https://site.com.br), sem curinga: {recusadas}")
    if origens:
        app.add_middleware(CORSMiddleware, allow_origins=origens, allow_credentials=False,
                           allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                           allow_headers=["Authorization", "Content-Type", "X-Api-Key"], max_age=600)

    @app.middleware("http")
    async def _cabecalhos(req, chamar):
        resp = await chamar(req)
        # Para quem chega direto na API. Pelo site, o nginx (web/nginx.conf) retira estes e põe os
        # dele, para o navegador não receber cabeçalho repetido.
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        if req.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
            # A API só devolve JSON e arquivos para baixar: nada dela carrega script, estilo ou quadro.
            if not (c.docs_abertos and req.url.path == "/api/docs"):
                resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        return resp

    @app.get("/api/saude", include_in_schema=False)
    def saude():
        """Para o healthcheck: diz só se está no ar (sem números nem detalhe do erro)."""
        try:
            with engine().connect() as con:
                con.execute(text("select 1"))
        except Exception:  # noqa: BLE001
            log.exception("Saúde: o banco não respondeu")
            return JSONResponse({"status": "DOWN"}, status_code=503)
        return {"status": "UP"}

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
