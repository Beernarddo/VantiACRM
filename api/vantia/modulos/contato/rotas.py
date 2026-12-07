"""Contatos (/api/contatos)."""
from vantia.modulos.contato import servico
from vantia.modulos.contato.servico import ContatoReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/contatos")


@r.get("")
def pesquisar(q: str | None = None, pagina: int | None = None):
    return servico.pesquisar(q, pagina)


@r.get("/{id}")
def detalhe(id: int):
    return servico.detalhe(id)


@r.post("", status=201)
def criar(req: ContatoReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: ContatoReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)
