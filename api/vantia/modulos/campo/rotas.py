"""Campos personalizados: qualquer usuário lê; só a sessão de suporte da Vantia cria e altera."""
from vantia.modulos.campo import servico
from vantia.modulos.campo.servico import CampoReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/campos")
_SUPORTE = {"papeis": ("SUPORTE",), "suporte": True}


@r.get("")
def listar(entidade: str | None = None):
    """entidade: CLIENTE, CONTATO, LEAD, OPORTUNIDADE (sem ela, todos)."""
    return servico.listar(servico.entidade_de(entidade))


@r.post("", status=201, **_SUPORTE)
def criar(req: CampoReq):
    return servico.criar(req)


@r.put("/{id}", **_SUPORTE)
def atualizar(id: int, req: CampoReq):
    return servico.atualizar(id, req)


@r.delete("/{id}", status=204, **_SUPORTE)
def remover(id: int):
    servico.remover(id)
