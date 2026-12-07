"""Modelos de mensagem (/api/modelos)."""
from vantia.modelos import ModeloMensagemCanal
from vantia.modulos.mensagem import servico
from vantia.nucleo.comum import Req, exigir, max_tam
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/modelos")


class ModeloReq(Req):
    canal: str | None = None
    nome: str | None = None
    assunto: str | None = None
    corpo: str | None = None


def _validar(req: ModeloReq) -> ModeloMensagemCanal:
    try:
        canal = None if req.canal is None else ModeloMensagemCanal[req.canal]
    except KeyError:
        raise invalido("Dados inválidos.") from None
    exigir(canal, "Escolha o canal.")
    exigir(req.nome, "Dê um nome ao modelo.")
    max_tam(req.nome, 80, "Nome muito longo.")
    max_tam(req.assunto, 160, "Assunto muito longo.")
    exigir(req.corpo, "Escreva a mensagem.")
    max_tam(req.corpo, 4000, "Mensagem muito longa.")
    return canal


@r.get("")
def listar():
    return servico.listar()


@r.post("", status=201)
def criar(req: ModeloReq):
    canal = _validar(req)
    return servico.criar(canal, req.nome, req.assunto, req.corpo)


@r.put("/{id}")
def atualizar(id: int, req: ModeloReq):
    canal = _validar(req)
    return servico.atualizar(id, canal, req.nome, req.assunto, req.corpo)


@r.delete("/{id}", status=204)
def remover(id: int):
    servico.remover(id)
