"""Banco de dados e isolamento entre empresas.

COMO O ISOLAMENTO FUNCIONA (leia antes de mexer):

1. Toda tabela de dados de cliente tem a coluna empresa_id e uma política de segurança por linha
   (RLS) no PostgreSQL: a linha só aparece, e só pode ser gravada, se empresa_id for a empresa da
   transação. Quem impõe é o BANCO, não o código: esquecer um "where empresa_id" não vaza nada.
2. A empresa da transação é o parâmetro "vantia.empresa", definido aqui a cada transação aberta.
3. SISTEMA (0) enxerga todas as empresas e só existe para login, cadastro, console e rotinas.
   NENHUMA (-1) não enxerga nada: é o valor quando ninguém definiu a empresa.
4. A API conecta com o papel "vantia_app", que não é dono das tabelas e não fura a RLS.

Uso: dentro de uma rota, `db()` devolve a sessão da requisição (já na empresa de quem está logado).
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

from sqlalchemy import BigInteger, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from vantia.config import config

SISTEMA = 0
NENHUMA = -1

_engine = None
_fabrica = None
_sessao: ContextVar[Session | None] = ContextVar("vantia_sessao", default=None)
_empresa: ContextVar[int] = ContextVar("vantia_empresa", default=NENHUMA)


def engine():
    global _engine, _fabrica
    if _engine is None:
        _engine = create_engine(config().db_url, pool_size=config().db_pool, max_overflow=10, pool_pre_ping=True)
        _fabrica = sessionmaker(_engine, expire_on_commit=False)
    return _engine


class Base(DeclarativeBase):
    pass


def empresa_atual() -> int:
    """Empresa da transação corrente (SISTEMA, NENHUMA ou o id)."""
    return _empresa.get()


def _empresa_para_insert() -> int | None:
    e = _empresa.get()
    # Como SISTEMA não há "empresa atual": quem grava informa o empresa_id à mão.
    return e if e > 0 else None


class DaEmpresa:
    """Base de toda entidade que pertence a uma empresa cliente (coluna empresa_id + RLS no banco)."""

    empresa_id: Mapped[int] = mapped_column(BigInteger, nullable=False, default=_empresa_para_insert)


@event.listens_for(Session, "after_begin")
def _definir_empresa(sessao: Session, transacao, conexao):
    # Vale só para esta transação (terceiro argumento true): conexão devolvida ao pool não carrega empresa.
    conexao.execute(text("select set_config('vantia.empresa', :e, true)"), {"e": str(sessao.info.get("empresa", NENHUMA))})


def db() -> Session:
    s = _sessao.get()
    if s is None:
        raise RuntimeError("Sem transação aberta (use dentro de uma rota ou de transacao())")
    return s


@contextmanager
def transacao(empresa_id: int) -> Iterator[Session]:
    """Abre uma transação PRÓPRIA na empresa dada (confirma ao sair, desfaz se der erro).

    É separada da transação de fora: o que for gravado aqui fica gravado mesmo que a de fora falhe
    (ex.: registrar "login falhou" na auditoria antes de responder 401).
    """
    engine()
    s: Session = _fabrica()
    s.info["empresa"] = int(empresa_id)
    t1 = _sessao.set(s)
    t2 = _empresa.set(int(empresa_id))
    try:
        yield s
        s.commit()
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()
        _sessao.reset(t1)
        _empresa.reset(t2)


def como_sistema():
    """Transação que enxerga todas as empresas. Use só em login, cadastro, console e rotinas."""
    return transacao(SISTEMA)


def como_empresa(empresa_id: int):
    return transacao(empresa_id)
