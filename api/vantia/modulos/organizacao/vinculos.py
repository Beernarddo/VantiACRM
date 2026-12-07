"""Oportunidades e atividades ligadas a um cliente ou contato, para as fichas.

Esses dois cadastros são de outro grupo de módulos (vendas). A consulta usa os modelos, que são
comuns; o formato da resposta (dto) é o do módulo dono, importado só na hora e só quando há o que
converter, para a ficha funcionar mesmo sem aquele módulo carregado.
"""
from __future__ import annotations

from importlib import import_module

from sqlalchemy import select

from vantia.modelos import Atividade, Oportunidade
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.db import db


def _dtos(modulo: str, itens: list) -> list[dict]:
    if not itens:
        return []
    dto = import_module(f"vantia.modulos.{modulo}.servico").dto
    return [dto(x) for x in itens]


def oportunidades(condicao) -> list[dict]:
    """Oportunidades que batem na condição, dentro da carteira de quem vê, da mais nova para a mais antiga."""
    itens = db().execute(select(Oportunidade).where(condicao, Escopo.visivel().filtrar(Oportunidade.responsavel_id))
                         .order_by(Oportunidade.criado_em.desc())).scalars().all()
    return _dtos("oportunidade", itens)


def atividades(condicao) -> list[dict]:
    """Atividades que batem na condição, dentro da carteira de quem vê: pendentes primeiro, por prazo."""
    itens = db().execute(select(Atividade).where(condicao, Escopo.visivel().filtrar(Atividade.responsavel_id))
                         .order_by(Atividade.concluida, Atividade.prazo, Atividade.criado_em.desc())).scalars().all()
    return _dtos("atividade", itens)
