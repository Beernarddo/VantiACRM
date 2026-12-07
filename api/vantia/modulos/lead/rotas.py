"""Leads (/api/leads): tabela, resumo, nota (pontuação), cadastro e conversão em oportunidade."""
import datetime as dt

from fastapi import Query

from vantia.modulos.lead import pontuacao, servico
from vantia.modulos.lead.pontuacao import RegraReq
from vantia.modulos.lead.servico import AtribuirReq, ConverterReq, DistribuirReq, Filtro, LeadReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/leads")


@r.get("")
def pesquisar(status: str | None = None, q: str | None = None,
              responsavel_id: int | None = Query(None, alias="responsavelId"), interesse: str | None = None,
              campanha: str | None = None, de: dt.date | None = None, ate: dt.date | None = None,
              pagina: int | None = None, ordem: str | None = None,
              sem_responsavel: bool = Query(False, alias="semResponsavel")):
    """status: NOVO, EM_CONTATO, QUALIFICADO, CONVERTIDO, DESCARTADO ou TODOS (padrão). de/ate = inclusão.
    semResponsavel=true: só a fila (leads sem responsável), que só a gestão vê."""
    f = Filtro(status, q, responsavel_id, interesse, campanha, de, ate, sem_responsavel)
    return servico.pesquisar_por_nota(f, pagina) if ordem == "nota" else servico.pesquisar(f, pagina)


@r.get("/pontuacao")
def ver_pontuacao():
    """Regras da nota do lead e os campos que elas podem usar."""
    return {"regras": pontuacao.listar(), "campos": pontuacao.campos_disponiveis()}


@r.put("/pontuacao")
def salvar_pontuacao(regras: list[RegraReq | None]):
    return pontuacao.salvar(regras)


@r.get("/resumo")
def resumo(q: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
           interesse: str | None = None, campanha: str | None = None, de: dt.date | None = None,
           ate: dt.date | None = None, sem_responsavel: bool = Query(False, alias="semResponsavel")):
    return servico.resumo(Filtro(None, q, responsavel_id, interesse, campanha, de, ate, sem_responsavel))


@r.get("/opcoes")
def opcoes():
    return servico.opcoes()


@r.get("/{id}")
def detalhe(id: int):
    return servico.detalhe(id)


@r.post("", status=201)
def criar(req: LeadReq):
    servico.validar(req)
    return servico.criar(req)


@r.post("/atribuir")
def atribuir(req: AtribuirReq):
    """Gestão: passa os leads `ids` (até 500) para `responsavelId`. Fila = leads sem responsável."""
    return servico.atribuir(req)


@r.post("/distribuir")
def distribuir(req: DistribuirReq):
    """Gestão: aplica o rodízio aos leads `ids` (até 500) que estão sem responsável."""
    return servico.distribuir(req)


@r.put("/{id}")
def atualizar(id: int, req: LeadReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.post("/{id}/converter")
def converter(id: int, req: ConverterReq | None = None):
    servico.validar_conversao(req)
    return servico.converter(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)
