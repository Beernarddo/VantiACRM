"""WebSocket /ws: entrega os eventos em tempo real para a tela e para sistemas externos.

Protocolo (mensagens em JSON):

  cliente -> {"tipo":"entrar","token":"<JWT da sessão ou chave vtk_...>","eventos":["lead.*"],"desde":123}
  servidor -> {"tipo":"pronto","empresaId":1,"usuario":{"id":7,"nome":"Ana"},"ultimoEvento":456}
  servidor -> {"tipo":"evento","id":457,"evento":"lead.criado","em":"2026-12-04T15:00:00","empresaId":1,"dados":{...}}
  cliente -> {"tipo":"assinar","eventos":["oportunidade.*","chat.mensagem"]}   (troca o filtro)
  cliente -> {"tipo":"ping"}        servidor -> {"tipo":"pong"}
  servidor -> {"tipo":"erro","erro":"mensagem"}  (e fecha, quando é erro de acesso)

- O token vai na primeira mensagem (não no endereço) para não ficar em registro de acesso de proxy.
- "eventos" aceita curinga; vazio ou ausente = todos. "desde" reenvia o que se perdeu (até 500).
- Cada pessoa só recebe o que pode ver: vendedor, só eventos do que é dele; gestor com equipe, os
  da equipe; administrador e chave de API, todos da empresa. Eventos pessoais só vão para os donos.
- Com várias réplicas da API, cada uma ouve o banco (LISTEN) e entrega aos seus próprios clientes.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field

import psycopg
from anyio import to_thread
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from psycopg.rows import dict_row

from vantia.config import config, dsn_psycopg
from vantia.nucleo import acesso
from vantia.nucleo.acesso import UsuarioLogado
from vantia.nucleo.erros import NegocioException
from vantia.nucleo.eventos import CANAL, casa, como_envelope
from vantia.nucleo.rotas import PREFIXO_CHAVE, autenticar, para_json

log = logging.getLogger("vantia.tempo_real")
router = APIRouter()

REVALIDAR_A_CADA = 300  # segundos: desativar alguém corta o WebSocket em até 5 minutos
MAX_REENVIO = 500


@dataclass(eq=False)
class Conexao:
    ws: WebSocket
    usuario: UsuarioLogado
    token: str
    padroes: list[str] = field(default_factory=list)
    validado_em: float = field(default_factory=time.time)

    def pode_receber(self, ev: dict) -> bool:
        if not casa(ev["tipo"], self.padroes):
            return False
        u = self.usuario
        if ev["usuarios"] is not None:
            # Evento pessoal: só para os donos. Integrações não recebem conversa interna.
            return not u.integracao and u.id in ev["usuarios"]
        if ev["responsavel_id"] is None and ev["tipo"].startswith("lead.") and u.papel == acesso.VENDEDOR and not u.integracao:
            # Lead sem responsável é a fila da gestão: vendedor não vê, nem em tempo real.
            return False
        if u.integracao or u.papel == acesso.ADMIN or ev["responsavel_id"] is None:
            return True
        if u.papel == acesso.GESTOR:
            return u.equipe is None or ev["responsavel_id"] in u.equipe
        return ev["responsavel_id"] == u.id


_conexoes: dict[int, set[Conexao]] = {}


def _dsn() -> str:
    return dsn_psycopg()


def _caminho_do_token(token: str) -> str:
    return "/api/integracao/ws" if token.startswith(PREFIXO_CHAVE) else "/ws"


async def _buscar(sql: str, params: tuple) -> list[dict]:
    """Lê eventos como SISTEMA (a entrega filtra por conexão)."""
    async with await psycopg.AsyncConnection.connect(_dsn(), row_factory=dict_row) as con:
        await con.execute("select set_config('vantia.empresa', '0', true)")
        cur = await con.execute(sql, params)
        return await cur.fetchall()


async def _enviar(c: Conexao, msg: dict) -> None:
    try:
        await c.ws.send_text(para_json(msg).decode())
    except Exception:  # noqa: BLE001  conexão morta: o laço de leitura dela tira da lista
        pass


async def _revalidar(c: Conexao) -> bool:
    try:
        c.usuario = await to_thread.run_sync(autenticar, c.token, _caminho_do_token(c.token))
        c.validado_em = time.time()
        return True
    except Exception:  # noqa: BLE001
        await _enviar(c, {"tipo": "erro", "erro": "Sessão encerrada. Entre de novo."})
        try:
            await c.ws.close(code=4401)
        except Exception:  # noqa: BLE001
            pass
        return False


async def _distribuir(ev: dict) -> None:
    for c in list(_conexoes.get(ev["empresa_id"], ())):
        if time.time() - c.validado_em > REVALIDAR_A_CADA and not await _revalidar(c):
            continue
        if c.pode_receber(ev):
            await _enviar(c, {"tipo": "evento", **como_envelope(ev)})


async def ouvir_banco() -> None:
    """Tarefa de fundo: escuta o NOTIFY do PostgreSQL e distribui. Reconecta sozinha se o banco cair."""
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(_dsn(), autocommit=True) as con:
                await con.execute(f"listen {CANAL}")
                log.info("Tempo real: ouvindo o banco")
                async for aviso in con.notifies():
                    try:
                        eid, empresa = (int(x) for x in aviso.payload.split(":"))
                    except ValueError:
                        continue
                    if not _conexoes.get(empresa):
                        continue  # ninguém dessa empresa conectado nesta réplica
                    linhas = await _buscar("select * from eventos where id = %s", (eid,))
                    if linhas:
                        await _distribuir(linhas[0])
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Tempo real: perdeu a conexão com o banco; tentando de novo em 3 s")
            await asyncio.sleep(3)


@router.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    c: Conexao | None = None
    try:
        try:
            primeira = json.loads(await asyncio.wait_for(websocket.receive_text(), timeout=15))
        except (asyncio.TimeoutError, ValueError):
            await websocket.send_text('{"tipo":"erro","erro":"Mande {\\"tipo\\":\\"entrar\\",\\"token\\":...} ao conectar."}')
            await websocket.close(code=4400)
            return
        token = str(primeira.get("token") or "")
        try:
            if primeira.get("tipo") != "entrar":
                raise NegocioException(401, "Entre na sua conta para continuar.")
            usuario = await to_thread.run_sync(autenticar, token, _caminho_do_token(token))
        except NegocioException as e:
            await websocket.send_text(para_json({"tipo": "erro", "erro": e.mensagem}).decode())
            await websocket.close(code=4401)
            return
        c = Conexao(websocket, usuario, token, [str(p) for p in (primeira.get("eventos") or [])][:50])
        _conexoes.setdefault(usuario.empresa_id, set()).add(c)

        ultimo = await _buscar("select coalesce(max(id), 0) as m from eventos where empresa_id = %s", (usuario.empresa_id,))
        await _enviar(c, {"tipo": "pronto", "empresaId": usuario.empresa_id,
                          "usuario": {"id": usuario.id, "nome": usuario.nome}, "ultimoEvento": ultimo[0]["m"]})
        desde = primeira.get("desde")
        if isinstance(desde, int) and desde >= 0:
            perdidos = await _buscar("select * from eventos where empresa_id = %s and id > %s order by id limit %s",
                                     (usuario.empresa_id, desde, MAX_REENVIO))
            for ev in perdidos:
                if c.pode_receber(ev):
                    await _enviar(c, {"tipo": "evento", **como_envelope(ev)})

        while True:
            try:
                msg = json.loads(await websocket.receive_text())
            except ValueError:
                continue
            if msg.get("tipo") == "ping":
                if time.time() - c.validado_em > REVALIDAR_A_CADA and not await _revalidar(c):
                    return
                await _enviar(c, {"tipo": "pong"})
            elif msg.get("tipo") == "assinar":
                c.padroes = [str(p) for p in (msg.get("eventos") or [])][:50]
                await _enviar(c, {"tipo": "assinado", "eventos": c.padroes})
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        log.exception("Tempo real: erro numa conexão")
    finally:
        if c is not None:
            grupo = _conexoes.get(c.usuario.empresa_id)
            if grupo is not None:
                grupo.discard(c)
                if not grupo:
                    _conexoes.pop(c.usuario.empresa_id, None)


def conectados() -> int:
    return sum(len(g) for g in _conexoes.values())
