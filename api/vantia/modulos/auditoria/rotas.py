"""Configurações › Auditoria: o administrador da empresa vê quem fez o quê na conta dele, inclusive o que
o suporte da Vantia fez ("Fulano (suporte Vantia: operador)") e cada vez que o suporte entrou. A sessão
de suporte também vê. Só leitura: ninguém altera nem apaga (o banco recusa)."""
import datetime as dt

from fastapi import Query

from vantia.modulos.auditoria import servico
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/auditoria", papeis=("ADMIN",))


@r.get("", suporte=True)
def listar(acao: str | None = None, usuario_id: int | None = Query(None, alias="usuarioId"),
           de: dt.date | None = None, ate: dt.date | None = None, pagina: int | None = None):
    return servico.listar(acao, usuario_id, de, ate, pagina)


@r.get("/acoes", suporte=True)
def acoes():
    return servico.ACOES
