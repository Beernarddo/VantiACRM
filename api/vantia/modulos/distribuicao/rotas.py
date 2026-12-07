"""Rodízio de leads (/api/distribuicao): todos leem, só a gestão altera."""
from vantia.modulos.distribuicao import servico
from vantia.modulos.distribuicao.servico import RegraReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/distribuicao")


@r.get("")
def listar():
    return servico.listar()


@r.put("")
def salvar(regras: list[RegraReq | None]):
    return servico.salvar(regras)
