"""Rotas da API: autenticação, empresa da requisição, transação e resposta em JSON.

Cada módulo cria um `Rotas("/api/prefixo")` e declara as rotas com @r.get / @r.post / @r.put /
@r.delete. A função da rota é SÍNCRONA e roda numa thread; quando ela começa, já existe:

- `db()`  : sessão do banco numa transação, na empresa de quem está logado (confirmada ao terminar
            sem erro, desfeita se a função lançar exceção);
- `eu()`  : o usuário logado (ou `operador()` nas rotas do Console).

Tipos de acesso (parâmetro `acesso`):
- "usuario" (padrão): pessoa logada no CRM. `papeis=("ADMIN","GESTOR")` restringe; `suporte=True`
                      libera também a sessão de suporte da Vantia mesmo fora dos papéis.
                      `sem_suporte="criar usuários"` PROÍBE a rota na sessão de suporte (403): é para
                      as ações de posse da conta (usuários, senhas, 2FA, chaves de API, webhooks,
                      conexões), que só o administrador do cliente faz.
- "integracao": chave de API (X-Api-Key ou Bearer vtk_...). Só em /api/integracao/.
- "publico": sem login; a função roda SEM transação (abra com como_sistema() quando precisar).
- "console": operador da Vantia logado no Console; roda como SISTEMA.
- "console_publico": login do Console; sem transação.

O retorno pode ser dict/list/dataclass/None (vira JSON; None vira 200 vazio ou o status pedido) ou
um Response do Starlette (arquivo, redirecionamento).
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import decimal
import enum
import inspect
import json
import logging
import threading
import time
from decimal import Decimal
from functools import wraps
from typing import Any, Callable

from fastapi import APIRouter, Request
from sqlalchemy import text
from sqlalchemy.exc import DataError
from starlette.responses import Response

from vantia.nucleo import acesso as _acesso
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import OperadorLogado, UsuarioLogado
from vantia.nucleo.db import SISTEMA, db, transacao
from vantia.nucleo.erros import AcessoNegado, NegocioException

log = logging.getLogger("vantia.rotas")

PREFIXO_CHAVE = "vtk_"
ROTA_INTEGRACAO = "/api/integracao/"
ROTA_CONSOLE = "/api/console/"
# Com senha provisória, só estas rotas funcionam até a pessoa trocar a senha.
_LIBERADO_COM_SENHA_PROVISORIA = {"/api/eu", "/api/eu/senha"}
# O mesmo no Console: operador com senha provisória só vê quem é e troca a senha.
_CONSOLE_COM_SENHA_PROVISORIA = {"/api/console/eu", "/api/console/eu/senha"}
_MSG_TROCAR_SENHA = "Troque a senha provisória para continuar."

# Trava de módulo por plano: o módulo de planos registra aqui uma função (caminho, usuario) que
# lança NegocioException(403) quando o plano da conta não inclui o módulo daquela rota.
_trava_de_modulo: Callable[[str, UsuarioLogado], None] | None = None


def definir_trava_de_modulo(fn: Callable[[str, UsuarioLogado], None]) -> None:
    global _trava_de_modulo
    _trava_de_modulo = fn


# ------------------------------------------------------------------ JSON


def _padrao(o: Any):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() and o.as_tuple().exponent >= 0 else float(o)
    if isinstance(o, dt.datetime):
        return o.isoformat()
    if isinstance(o, (dt.date, dt.time)):
        return o.isoformat()
    if isinstance(o, enum.Enum):
        return o.value
    if dataclasses.is_dataclass(o) and not isinstance(o, type):
        return dataclasses.asdict(o)
    if isinstance(o, (set, frozenset, tuple)):
        return list(o)
    if hasattr(o, "model_dump"):
        return o.model_dump(by_alias=True)
    raise TypeError(f"Não sei transformar {type(o).__name__} em JSON")


def para_json(valor: Any) -> bytes:
    return json.dumps(valor, default=_padrao, ensure_ascii=False, separators=(",", ":")).encode()


def _responder(valor: Any, status: int) -> Response:
    if isinstance(valor, Response):
        return valor
    if valor is None:
        return Response(status_code=status)
    return Response(para_json(valor), status_code=status, media_type="application/json")


# ------------------------------------------------------------------ autenticação


def _token(req: Request) -> str | None:
    h = req.headers.get("authorization")
    if h and h.startswith("Bearer "):
        return h[7:].strip()
    return req.headers.get("x-api-key")


def _nao_autorizado(msg: str) -> NegocioException:
    return NegocioException(401, msg)


_ultimo_uso: dict[int, float] = {}
_trava_uso = threading.Lock()


def _marcar_uso(usuario_id: int) -> None:
    """"Último acesso" de verdade: no máximo uma gravação a cada 10 minutos por pessoa."""
    agora = time.time()
    with _trava_uso:
        if agora - _ultimo_uso.get(usuario_id, 0) < 600:
            return
        _ultimo_uso[usuario_id] = agora
    try:
        with db().begin_nested():  # se falhar, não estraga a transação da rota
            db().execute(text("update usuarios set ultimo_acesso = :a where id = :i"), {"a": dt.datetime.now(), "i": usuario_id})
    except Exception:  # noqa: BLE001  marcar uso nunca derruba a requisição
        log.debug("não marcou uso", exc_info=True)


def autenticar_usuario(token: str, caminho: str) -> UsuarioLogado:
    """Confere o token E o banco (desativar alguém corta o acesso na hora). Precisa de transação como SISTEMA
    ou na empresa do token já aberta; aqui abrimos uma só para ler."""
    try:
        c = seguranca.jwt_ler(token)
        # O desafio da verificação em duas etapas e o login do Console não são sessão do CRM.
        if c.get("etapa") is not None:
            raise _nao_autorizado("Sessão inválida.")
        if c.get("op") is not None:
            raise _nao_autorizado("Login do Console não vale no CRM.")
        usuario_id = int(c["sub"])
        empresa_id = int(c["emp"])
        suporte = c.get("supNome")
        versao = int(c.get("sv") or 0)
        operador_id = int(c["sup"]) if suporte is not None else None
        versao_operador = int(c.get("svo") or 0)
    except NegocioException:
        raise
    except Exception:  # noqa: BLE001
        raise _nao_autorizado("Sessão expirada. Entre de novo.") from None
    if empresa_id <= 0:
        raise _nao_autorizado("Sessão inválida.")
    with transacao(empresa_id) as s:
        u = s.execute(text("select id, nome, email, papel, ativo, trocar_senha, plataforma, sessao_versao "
                           "from usuarios where id = :i"), {"i": usuario_id}).mappings().first()
        e = s.execute(text("select ativa, bloqueio_motivo from empresas where id = :i"), {"i": empresa_id}).mappings().first()
        if suporte is not None:
            # A sessão de suporte vale enquanto o operador que a abriu continuar ativo e com a mesma
            # versão de sessão (desativar o operador ou trocar a senha dele derruba também o suporte).
            # A tabela de operadores só abre em modo SISTEMA (política da migração V38): leitura à parte.
            with transacao(SISTEMA) as s0:
                o = s0.execute(text("select ativo, sessao_versao from operadores where id = :i"), {"i": operador_id}).mappings().first()
            if o is None or not o["ativo"] or o["sessao_versao"] != versao_operador:
                raise _nao_autorizado("A sessão de suporte terminou. Abra de novo pelo Console.")
        elif u is not None and u["ativo"] and u["sessao_versao"] != versao:
            # A senha foi trocada/redefinida, o 2FA mudou ou a pessoa foi desativada depois deste token.
            raise _nao_autorizado("Sua sessão terminou. Entre de novo.")
        # Suporte da Vantia entra mesmo em conta suspensa (para resolver o problema).
        empresa_ativa = e is not None and (e["ativa"] or suporte is not None)
        if u is None or not u["ativo"] or not empresa_ativa:
            raise _nao_autorizado(
                f"Conta suspensa: {e['bloqueio_motivo']}. Fale com a Vantia Tech."
                if e is not None and not e["ativa"] and e["bloqueio_motivo"]
                else "Acesso desativado. Fale com o administrador da sua empresa.")
        if u["trocar_senha"] and suporte is None and caminho not in _LIBERADO_COM_SENHA_PROVISORIA:
            raise NegocioException(403, _MSG_TROCAR_SENHA)
        # Gestor com time vê ele + a equipe. Sem ninguém na equipe: sem restrição (como antes dos times).
        equipe = None
        if u["papel"] == _acesso.GESTOR:
            membros = [r[0] for r in s.execute(text("select id from usuarios where gestor_id = :g"), {"g": usuario_id})]
            if membros:
                equipe = membros + [usuario_id]
    return UsuarioLogado(id=u["id"], empresa_id=empresa_id, papel=u["papel"], nome=u["nome"], email=u["email"],
                         equipe=equipe, suporte_vantia=suporte, plataforma=False)


def autenticar_chave(segredo: str) -> UsuarioLogado:
    with transacao(SISTEMA) as s:
        c = s.execute(text(
            "select c.id, c.nome, c.empresa_id, c.revogada, c.ultimo_uso, u.id as dono_id, u.email, u.ativo, u.papel, e.ativa "
            "from chaves_api c join usuarios u on u.id = c.criado_por_id join empresas e on e.id = c.empresa_id "
            "where c.hash = :h"), {"h": seguranca.sha256_hex(segredo)}).mappings().first()
        if c is None or c["revogada"]:
            raise _nao_autorizado("Chave de API inválida ou revogada.")
        if not c["ativa"] or not c["ativo"] or c["papel"] != _acesso.ADMIN:
            raise _nao_autorizado("Chave de API sem efeito: quem a criou não é mais administrador ativo.")
        agora = dt.datetime.now()
        # Marca o último uso (no máximo uma gravação por minuto por chave).
        if c["ultimo_uso"] is None or c["ultimo_uso"] < agora - dt.timedelta(minutes=1):
            s.execute(text("update chaves_api set ultimo_uso = :a where id = :i"), {"a": agora, "i": c["id"]})
    return UsuarioLogado(id=c["dono_id"], empresa_id=c["empresa_id"], papel=_acesso.ADMIN,
                         nome="Integração " + c["nome"], email=c["email"], integracao=True, chave_api_id=c["id"])


def autenticar_operador(token: str, caminho: str = "") -> OperadorLogado:
    try:
        c = seguranca.jwt_ler(token)
        if c.get("etapa") is not None or c.get("op") is None:
            raise ValueError
        operador_id = int(c["sub"])
        versao = int(c.get("sv") or 0)
    except Exception:  # noqa: BLE001
        raise _nao_autorizado("Entre no Console Vantia.") from None
    with transacao(SISTEMA) as s:
        o = s.execute(text("select id, nome, email, trocar_senha, sessao_versao from operadores where id = :i and ativo = true"),
                      {"i": operador_id}).mappings().first()
    if o is None:
        raise _nao_autorizado("Acesso ao Console desativado.")
    if o["sessao_versao"] != versao:
        # Senha trocada/redefinida ou 2FA zerado depois deste token.
        raise _nao_autorizado("Sua sessão do Console terminou. Entre de novo.")
    if o["trocar_senha"] and caminho not in _CONSOLE_COM_SENHA_PROVISORIA:
        raise NegocioException(403, _MSG_TROCAR_SENHA)
    return OperadorLogado(id=o["id"], nome=o["nome"], email=o["email"])


def autenticar(token: str | None, caminho: str) -> UsuarioLogado:
    """Pessoa (JWT) ou integração (chave de API), conforme a rota. Usado também pelo WebSocket."""
    if not token:
        raise _nao_autorizado("Entre na sua conta para continuar.")
    eh_chave = token.startswith(PREFIXO_CHAVE)
    rota_integracao = caminho.startswith(ROTA_INTEGRACAO)
    # Chave de API só abre a API de integração; login de pessoa não abre a integração.
    if eh_chave != rota_integracao:
        raise _nao_autorizado("Chave de API só vale para /api/integracao." if eh_chave
                              else "Use uma chave de API (Configurações > Integrações).")
    return autenticar_chave(token) if eh_chave else autenticar_usuario(token, caminho)


def _ip(req: Request) -> str | None:
    """A regra (quando o X-Forwarded-For vale) está em acesso.ip_do_cliente: só lá."""
    return _acesso.ip_do_cliente(req.client.host if req.client else None, req.headers.get("x-forwarded-for"))


# ------------------------------------------------------------------ o embrulho de cada rota

_DADOS_INVALIDOS = "Dados inválidos."
_INT64 = 2 ** 63


def _recusar_absurdos(valores: dict) -> None:
    """Parâmetro do endereço que o banco não aceita: texto com o caractere NUL e número que não cabe
    num BIGINT (um id com 20 dígitos). É entrada malformada: 400, não erro 500."""
    for v in valores.values():
        if (isinstance(v, str) and "\x00" in v) or (isinstance(v, int) and not isinstance(v, bool) and not -_INT64 <= v < _INT64):
            raise NegocioException(400, _DADOS_INVALIDOS)


def _suporte_nao_pode(oque) -> NegocioException:
    acao = oque if isinstance(oque, str) else "fazer isso"
    return NegocioException(403, f"A sessão de suporte não pode {acao}; peça ao administrador da empresa.")


def _embrulhar(f: Callable, acesso: str, papeis: tuple[str, ...] | None, suporte: bool, status: int,
               sem_suporte: bool | str = False) -> Callable:
    sig = inspect.signature(f)

    @wraps(f)
    def rota(*args, requisicao_http: Request, **kwargs):
        try:
            _recusar_absurdos(kwargs)
            return _atender(args, kwargs, requisicao_http)
        except (DataError, decimal.InvalidOperation, OverflowError) as e:
            # O banco (ou a conta) recusou o VALOR: texto com NUL, número grande demais para a coluna,
            # NaN/Infinito. A transação da rota já foi desfeita; para quem chamou é dado inválido.
            # Só o tipo do erro vai para o log: a mensagem do banco traz os valores enviados.
            log.info("Dado recusado em %s %s (%s)", requisicao_http.method, requisicao_http.url.path, type(e).__name__)
            raise NegocioException(400, _DADOS_INVALIDOS) from None

    def _atender(args, kwargs, requisicao_http: Request):
        if "requisicao_http" in sig.parameters:
            kwargs["requisicao_http"] = requisicao_http
        caminho = requisicao_http.url.path
        t_ip = _acesso._ip.set(_ip(requisicao_http))
        try:
            if acesso in ("publico", "console_publico"):
                return _responder(f(*args, **kwargs), status)

            if acesso == "console":
                op = autenticar_operador(_token(requisicao_http) or "", caminho)
                t_op = _acesso._operador.set(op)
                try:
                    with transacao(SISTEMA):
                        return _responder(f(*args, **kwargs), status)
                finally:
                    _acesso._operador.reset(t_op)

            u = autenticar(_token(requisicao_http), caminho)
            if acesso == "integracao" and not u.integracao:
                raise _nao_autorizado("Use uma chave de API (Configurações > Integrações).")
            t_u = _acesso._usuario.set(u)
            try:
                with transacao(u.empresa_id):
                    # A trava do plano vem antes da conferência de papel (a explicação do plano é a mais útil).
                    if _trava_de_modulo is not None:
                        _trava_de_modulo(caminho, u)
                    if papeis and u.papel not in papeis and not (suporte and u.suporte_vantia):
                        raise AcessoNegado()
                    # Ação de posse da conta: o suporte da Vantia não faz, nem como administrador.
                    if sem_suporte and u.suporte_vantia is not None:
                        raise _suporte_nao_pode(sem_suporte)
                    # Sessão de suporte da Vantia não conta como uso do cliente.
                    if not u.integracao and u.suporte_vantia is None:
                        _marcar_uso(u.id)
                    return _responder(f(*args, **kwargs), status)
            finally:
                _acesso._usuario.reset(t_u)
        finally:
            _acesso._ip.reset(t_ip)

    params = [p for p in sig.parameters.values() if p.name != "requisicao_http"]
    params.append(inspect.Parameter("requisicao_http", inspect.Parameter.KEYWORD_ONLY, annotation=Request))
    rota.__signature__ = sig.replace(parameters=params, return_annotation=inspect.Signature.empty)
    rota.__annotations__ = {**{k: v for k, v in getattr(f, "__annotations__", {}).items() if k != "return"},
                            "requisicao_http": Request}
    return rota


class Rotas:
    """Conjunto de rotas de um módulo. Veja o texto no topo do arquivo."""

    def __init__(self, prefixo: str, *, acesso: str = "usuario", papeis: tuple[str, ...] | None = None, etiqueta: str | None = None):
        self.router = APIRouter(prefix=prefixo, tags=[etiqueta or prefixo.removeprefix("/api/").split("/")[0]])
        self._acesso = acesso
        self._papeis = papeis

    def _rota(self, metodo: str, caminho: str, *, acesso=None, papeis=None, suporte=False, status=200,
              sem_suporte: bool | str = False, **kw):
        """sem_suporte: True ou o que a rota faz ("criar usuários"), para a mensagem do 403."""

        def decorar(f):
            emb = _embrulhar(f, acesso or self._acesso, papeis if papeis is not None else self._papeis, suporte, status,
                             sem_suporte)
            self.router.add_api_route(caminho, emb, methods=[metodo], status_code=status, response_model=None, **kw)
            return f

        return decorar

    def get(self, caminho: str = "", **kw):
        return self._rota("GET", caminho, **kw)

    def post(self, caminho: str = "", **kw):
        return self._rota("POST", caminho, **kw)

    def put(self, caminho: str = "", **kw):
        return self._rota("PUT", caminho, **kw)

    def patch(self, caminho: str = "", **kw):
        return self._rota("PATCH", caminho, **kw)

    def delete(self, caminho: str = "", **kw):
        return self._rota("DELETE", caminho, **kw)
