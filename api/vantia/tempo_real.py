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
- Cada pessoa só recebe o que pode ver (a regra está em `Conexao.pode_receber`): vendedor, só eventos
  do que é dele; gestor com equipe, os da equipe; administrador e chave de API, todos da empresa.
  Evento SEM responsável só vai para a gestão (administrador e gestor sem time), a não ser os tipos
  listados em BASE_COMUM / FILA_DA_GESTAO / SEM_DONO_PARA_QUEM_ATENDE, que seguem a mesma regra da
  API. Eventos pessoais só vão para os donos.
- Sessão que deixa de valer cai na hora: o banco avisa (canal `vantia_sessoes`, gatilhos da migração
  V38) quando um usuário é desativado, muda de papel/time/senha ou a empresa é suspensa, e todas as
  conexões daquela empresa são conferidas de novo. Além disso, cada conexão é conferida a cada minuto.
- Limites: no máximo MAX_POR_USUARIO conexões por pessoa (ou por chave de API) e MAX_POR_EMPRESA por
  empresa; mensagens do cliente com mais de MAX_MENSAGEM caracteres encerram a conexão.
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
from vantia.nucleo import rotas as _rotas
from vantia.nucleo.eventos import CANAL, casa, como_envelope
from vantia.nucleo.rotas import PREFIXO_CHAVE, autenticar, para_json

log = logging.getLogger("vantia.tempo_real")
router = APIRouter()

# Rede de segurança: o normal é o banco avisar na hora (CANAL_SESSOES); se o aviso se perder, a sessão
# desativada cai em até um minuto.
REVALIDAR_A_CADA = 60
MAX_REENVIO = 500
MAX_POR_USUARIO = 12     # abas/aparelhos da mesma pessoa (ou conexões da mesma chave de API)
MAX_POR_EMPRESA = 600
MAX_MENSAGEM = 8192      # caracteres de uma mensagem do cliente (entrar, assinar, ping)
# Canal em que o banco avisa "as sessões desta empresa mudaram" (payload = id da empresa). Ver V38.
CANAL_SESSOES = "vantia_sessoes"

# Clientes e contatos são a base comum da empresa: a API mostra a todos, o tempo real também. Os
# eventos desses tipos só levam o que qualquer pessoa da empresa já vê na lista (nome, CNPJ, situação,
# telefone do contato): nada de valores.
BASE_COMUM = ("organizacao.", "contato.")
# Lead sem responsável é a fila da gestão: todo gestor (com ou sem time) vê a fila pela API.
FILA_DA_GESTAO = ("lead.",)
# Conversa de cliente ainda sem dono aparece para todos em Conversas (alguém precisa atender):
# a mesma regra de canal.servico._visiveis.
SEM_DONO_PARA_QUEM_ATENDE = ("mensagem.",)


@dataclass(eq=False)
class Conexao:
    ws: WebSocket
    usuario: UsuarioLogado
    token: str
    padroes: list[str] = field(default_factory=list)
    validado_em: float = field(default_factory=time.time)

    def pode_receber(self, ev: dict) -> bool:
        """A REGRA de quem recebe o quê. Na dúvida, não entrega: evento sem responsável é da gestão."""
        tipo = ev["tipo"]
        if not casa(tipo, self.padroes):
            return False
        u = self.usuario
        if ev["usuarios"] is not None:
            # Evento pessoal: só para os donos. Integrações não recebem conversa interna.
            return not u.integracao and u.id in ev["usuarios"]
        if u.integracao or u.papel == acesso.ADMIN:
            return True
        if tipo.startswith(BASE_COMUM):
            return True
        gestor = u.papel == acesso.GESTOR
        dono = ev["responsavel_id"]
        if dono is None:
            # Sem dono: contrato/faturamento de cliente sem responsável, usuario.*, teste.ping, pedido de
            # loja sem oportunidade... Nada disso vai para vendedor nem para gestor de um time só.
            if tipo.startswith(SEM_DONO_PARA_QUEM_ATENDE):
                return True
            if gestor and tipo.startswith(FILA_DA_GESTAO):
                return True
            return gestor and u.equipe is None
        if gestor:
            return u.equipe is None or dono in u.equipe
        return dono == u.id

    @property
    def dono(self) -> tuple:
        """Quem conta para o limite de conexões: a pessoa, ou a chave de API."""
        u = self.usuario
        return ("chave", u.chave_api_id) if u.integracao else ("usuario", u.id)


_conexoes: dict[int, set[Conexao]] = {}


def _dsn() -> str:
    return dsn_psycopg()


def _caminho_do_token(token: str) -> str:
    return "/api/integracao/ws" if token.startswith(PREFIXO_CHAVE) else "/ws"


class _Leitor:
    """Uma conexão só para ler os eventos (antes abria uma por evento). É do laço de eventos em que foi
    criada: se o laço mudar (testes) ou a conexão cair, abre outra."""

    def __init__(self) -> None:
        self.laco = asyncio.get_running_loop()
        self.trava = asyncio.Lock()
        self.con: psycopg.AsyncConnection | None = None

    async def buscar(self, sql: str, params: tuple) -> list[dict]:
        async with self.trava:
            for tentativa in (1, 2):
                try:
                    if self.con is None or self.con.closed:
                        self.con = await psycopg.AsyncConnection.connect(_dsn(), row_factory=dict_row, autocommit=True)
                    # Lê como SISTEMA só dentro desta transação (a entrega filtra por conexão).
                    async with self.con.transaction():
                        await self.con.execute("select set_config('vantia.empresa', '0', true)")
                        cur = await self.con.execute(sql, params)
                        return await cur.fetchall()
                except psycopg.OperationalError:
                    await self.fechar()
                    if tentativa == 2:
                        raise
        return []

    async def fechar(self) -> None:
        con, self.con = self.con, None
        if con is not None:
            try:
                await con.close()
            except Exception:  # noqa: BLE001  já estava morta
                pass


_leitor: _Leitor | None = None


async def _buscar(sql: str, params: tuple) -> list[dict]:
    """Lê eventos como SISTEMA (a entrega filtra por conexão)."""
    global _leitor
    if _leitor is None or _leitor.laco is not asyncio.get_running_loop():
        _leitor = _Leitor()
    return await _leitor.buscar(sql, params)


def _tirar(c: Conexao) -> None:
    grupo = _conexoes.get(c.usuario.empresa_id)
    if grupo is not None:
        grupo.discard(c)
        if not grupo:
            _conexoes.pop(c.usuario.empresa_id, None)


def _autenticar(token: str) -> UsuarioLogado:
    """Sessão (ou chave de API) válida agora, no banco, e com o plano que libera a integração."""
    caminho = _caminho_do_token(token)
    u = autenticar(token, caminho)
    # A mesma trava de plano das rotas: chave de API só ouve eventos se o plano tem "API e planilhas".
    trava = _rotas._trava_de_modulo
    if trava is not None:
        trava(caminho, u)
    return u


async def _enviar(c: Conexao, msg: dict) -> None:
    try:
        await c.ws.send_text(para_json(msg).decode())
    except Exception:  # noqa: BLE001  conexão morta: o laço de leitura dela tira da lista
        pass


async def _revalidar(c: Conexao) -> bool:
    """Confere a sessão no banco de novo (pega também mudança de papel e de time). Se não vale mais,
    avisa, fecha e tira da lista na hora (nenhum evento a mais chega a ela)."""
    try:
        novo = await to_thread.run_sync(_autenticar, c.token)
        if novo.empresa_id != c.usuario.empresa_id:
            raise NegocioException(401, "Sessão inválida.")
        c.usuario = novo
        c.validado_em = time.time()
        return True
    except Exception as e:  # noqa: BLE001
        if not isinstance(e, NegocioException):
            # Banco fora do ar não é "sessão inválida", mas na dúvida a conexão cai (o cliente reconecta).
            log.warning("Tempo real: não deu para conferir a sessão (%s); conexão encerrada", type(e).__name__)
        _tirar(c)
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


async def _revalidar_empresa(empresa_id: int) -> None:
    """O banco avisou que algo de sessão mudou nesta empresa (usuário desativado, papel, time, senha,
    conta suspensa ou reativada): confere agora cada conexão dela. Quem perdeu o acesso cai aqui."""
    for c in list(_conexoes.get(empresa_id, ())):
        await _revalidar(c)


async def ouvir_banco() -> None:
    """Tarefa de fundo: escuta o NOTIFY do PostgreSQL e distribui. Reconecta sozinha se o banco cair."""
    while True:
        try:
            async with await psycopg.AsyncConnection.connect(_dsn(), autocommit=True) as con:
                await con.execute(f"listen {CANAL}")
                await con.execute(f"listen {CANAL_SESSOES}")
                log.info("Tempo real: ouvindo o banco")
                async for aviso in con.notifies():
                    if aviso.channel == CANAL_SESSOES:
                        try:
                            await _revalidar_empresa(int(aviso.payload))
                        except ValueError:
                            pass
                        except Exception:  # noqa: BLE001  uma conexão com problema não para o laço
                            log.exception("Tempo real: falha ao conferir as sessões da empresa %s", aviso.payload)
                        continue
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
            bruto = await asyncio.wait_for(websocket.receive_text(), timeout=15)
            primeira = json.loads(bruto) if len(bruto) <= MAX_MENSAGEM else None
            if not isinstance(primeira, dict):
                raise ValueError
        except (asyncio.TimeoutError, ValueError):
            await websocket.send_text('{"tipo":"erro","erro":"Mande {\\"tipo\\":\\"entrar\\",\\"token\\":...} ao conectar."}')
            await websocket.close(code=4400)
            return
        token = str(primeira.get("token") or "")
        try:
            if primeira.get("tipo") != "entrar":
                raise NegocioException(401, "Entre na sua conta para continuar.")
            usuario = await to_thread.run_sync(_autenticar, token)
        except NegocioException as e:
            await websocket.send_text(para_json({"tipo": "erro", "erro": e.mensagem}).decode())
            await websocket.close(code=4401)
            return
        nova = Conexao(websocket, usuario, token, _padroes(primeira.get("eventos")))
        grupo = _conexoes.setdefault(usuario.empresa_id, set())
        if len(grupo) >= MAX_POR_EMPRESA or sum(1 for x in grupo if x.dono == nova.dono) >= MAX_POR_USUARIO:
            if not grupo:
                _conexoes.pop(usuario.empresa_id, None)
            await websocket.send_text('{"tipo":"erro","erro":"Conexões demais abertas ao mesmo tempo. Feche as que não usa."}')
            await websocket.close(code=4429)
            return
        c = nova
        grupo.add(c)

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
            bruto = await websocket.receive_text()
            if len(bruto) > MAX_MENSAGEM:
                await _enviar(c, {"tipo": "erro", "erro": "Mensagem grande demais."})
                await websocket.close(code=4400)
                return
            try:
                msg = json.loads(bruto)
            except ValueError:
                continue
            if not isinstance(msg, dict):
                continue
            if msg.get("tipo") == "ping":
                if time.time() - c.validado_em > REVALIDAR_A_CADA and not await _revalidar(c):
                    return
                await _enviar(c, {"tipo": "pong"})
            elif msg.get("tipo") == "assinar":
                c.padroes = _padroes(msg.get("eventos"))
                await _enviar(c, {"tipo": "assinado", "eventos": c.padroes})
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        log.exception("Tempo real: erro numa conexão")
    finally:
        if c is not None:
            _tirar(c)


def _padroes(eventos) -> list[str]:
    """Filtro pedido pelo cliente: até 50 padrões curtos."""
    return [str(p)[:80] for p in eventos][:50] if isinstance(eventos, list) else []


def conectados() -> int:
    return sum(len(g) for g in _conexoes.values())
