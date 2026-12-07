"""Atividades (Agenda): listas por filtro, calendário e o ciclo criar/alterar/concluir/excluir."""
import datetime as dt

from fastapi import Query

from vantia.modulos.atividade import servico
from vantia.modulos.atividade.servico import AtividadeReq
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/atividades")


class ConcluirReq(Req):
    concluida: bool | None = None


@r.get("")
def listar(filtro: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
           pagina: int | None = None):
    """filtro: atrasadas, hoje (padrão), proximas, sem-prazo, concluidas."""
    return servico.listar(filtro, responsavel_id, pagina)


@r.get("/calendario")
def calendario(de: dt.date | None = None, ate: dt.date | None = None,
               responsavel_id: int | None = Query(None, alias="responsavelId")):
    return servico.calendario(de, ate, responsavel_id)


@r.post("", status=201)
def criar(req: AtividadeReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: AtividadeReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.post("/{id}/concluir")
def concluir(id: int, req: ConcluirReq | None = None):
    """Sem corpo (ou sem "concluida") conclui; {"concluida": false} reabre."""
    return servico.concluir(id, req is None or req.concluida is not False)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)
