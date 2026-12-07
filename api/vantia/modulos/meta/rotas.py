"""Metas do mês e ranking da equipe."""
from vantia.modulos.meta import servico
from vantia.modulos.meta.servico import MetaReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/metas")


@r.get("")
def ranking(mes: str | None = None):
    """mes = AAAA-MM (padrão: mês atual)."""
    return servico.ranking(mes)


@r.put("/{mes}")
def definir(mes: str, metas: list[MetaReq]):
    return servico.definir(mes, metas)
