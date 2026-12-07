"""Configurações › Auditoria (só a sessão de suporte da Vantia)."""
import datetime as dt

from fastapi import Query

from vantia.modulos.auditoria import servico
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/auditoria", papeis=("SUPORTE",))


@r.get("", suporte=True)
def listar(acao: str | None = None, usuario_id: int | None = Query(None, alias="usuarioId"),
           de: dt.date | None = None, ate: dt.date | None = None, pagina: int | None = None):
    return servico.listar(acao, usuario_id, de, ate, pagina)


@r.get("/acoes", suporte=True)
def acoes():
    return servico.ACOES
