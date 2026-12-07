"""Motivos de perda: todos leem; a gestão (administrador e gestor) edita a lista."""
from vantia.modulos.perda import servico
from vantia.modulos.perda.servico import MotivoReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/motivos-perda")


@r.get("")
def listar(inativos: bool = False):
    return servico.listar(inativos)


@r.put("")
def salvar(lista: list[MotivoReq | None]):
    return servico.salvar(lista)
