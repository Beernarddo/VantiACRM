"""Chat interno da equipe (/api/chat)."""
from vantia.modulos.chat import servico
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/chat")


class TextoReq(Req):
    texto: str | None = None


class GrupoReq(Req):
    nome: str | None = None
    membros: list[int | None] | None = None


@r.get("")
def lista():
    return servico.lista()


@r.get("/pessoa/{id}")
def pessoa(id: int):
    return servico.pessoa(id)


@r.post("/pessoa/{id}", status=201)
def enviar_pessoa(id: int, req: TextoReq):
    return servico.enviar_pessoa(id, req.texto)


@r.get("/grupo/{id}")
def grupo(id: int):
    return servico.grupo(id)


@r.post("/grupo/{id}", status=201)
def enviar_grupo(id: int, req: TextoReq):
    return servico.enviar_grupo(id, req.texto)


@r.post("/grupos", status=201)
def criar_grupo(req: GrupoReq):
    return {"id": servico.criar_grupo(req)}


@r.put("/grupos/{id}")
def editar_grupo(id: int, req: GrupoReq):
    servico.editar_grupo(id, req)


@r.post("/grupos/{id}/sair")
def sair(id: int):
    servico.sair_grupo(id)


@r.delete("/mensagens/{id}")
def apagar(id: int):
    servico.apagar(id)
