"""Sino do topo: os avisos de quem está logado."""
from vantia.modulos.notificacao import servico
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/notificacoes")


@r.get("")
def minhas():
    return servico.minhas()
