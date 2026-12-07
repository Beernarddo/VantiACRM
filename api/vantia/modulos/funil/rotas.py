"""Etapas do funil: todos leem; gestão ajusta as regras; só o administrador muda a lista."""
from vantia.modulos.funil import servico
from vantia.modulos.funil.servico import EtapaReq, RegrasReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/funil/etapas", etiqueta="funil")


@r.get("")
def etapas():
    return servico.etapas()


@r.get("/campos")
def campos():
    """Campos que podem ser exigidos numa etapa (fixos + personalizados da oportunidade)."""
    return servico.campos_disponiveis()


@r.put("/{id}/regras")
def regras(id: int, req: RegrasReq):
    return servico.salvar_regras(id, req)


@r.put("", papeis=("ADMIN",))
def salvar(etapas: list[EtapaReq | None]):
    return servico.salvar(etapas)
