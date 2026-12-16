"""Prospecção > Buscar: procura de uma vez em clientes, leads e contatos, por nome, CNPJ,
e-mail ou telefone (só os dígitos). Serve para não prospectar quem já está na base: mostra
que o lead existe e de quem é, mesmo quando é de outro vendedor (sem abrir o registro).

Lead que a pessoa NÃO pode abrir sai só com o mínimo para ela saber que já existe e com quem falar:
razão social, status e responsável (sem CNPJ, telefone, e-mail nem nome do contato). A fila de leads
sem responsável é da gestão: vendedor não a enxerga, nem pela busca.
"""
from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from vantia.modelos import Lead
from vantia.modulos.contato import servico as contatos
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.acesso import Escopo, ve_tudo
from vantia.nucleo.comum import like, ref
from vantia.nucleo.db import db

LIMITE = 10


def buscar(q: str | None) -> dict:
    termo = "" if q is None else q.strip()
    if len(termo) < 2:
        return {"q": termo, "clientes": [], "leads": [], "contatos": []}
    clientes = organizacoes.pesquisar(organizacoes.Filtro(q=termo), 0)["itens"][:LIMITE]
    pessoas = contatos.pesquisar(termo, 0)["itens"][:LIMITE]
    gestao, visivel = ve_tudo(), Escopo.visivel()
    achados = []
    for l in db().execute(_leads(termo, gestao)).scalars():
        # O mesmo critério de abrir o lead (acesso.exigir_ver): a fila é da gestão; o resto segue o escopo.
        abre = gestao if l.responsavel_id is None else visivel.inclui(l.responsavel_id)
        achados.append({"id": l.id, "razaoSocial": l.razao_social, "status": l.status, "responsavel": ref(l.responsavel),
                        "cnpj": l.cnpj if abre else None, "contatoNome": l.contato_nome if abre else None,
                        "telefone": l.telefone if abre else None, "podeAbrir": abre})
    return {"q": termo, "clientes": clientes, "leads": achados, "contatos": pessoas}


def _leads(termo: str, gestao: bool):
    """Leads da empresa toda (de propósito sem o escopo do vendedor: é para ele saber que já existe),
    menos a fila sem responsável para quem não é da gestão."""
    q = like(termo)
    digitos = re.sub(r"\D", "", termo)
    ou = [func.lower(Lead.razao_social).like(q),
          func.lower(func.coalesce(Lead.contato_nome, "")).like(q),
          func.lower(func.coalesce(Lead.email, "")).like(q)]
    if len(digitos) >= 3:
        ou.append(func.coalesce(Lead.cnpj, "").like(f"%{digitos}%"))
        ou.append(func.coalesce(Lead.busca_telefone, "").like(f"%{digitos}%"))
    da_fila = [] if gestao else [Lead.responsavel_id.is_not(None)]
    return (select(Lead).options(joinedload(Lead.responsavel)).where(or_(*ou), *da_fila)
            .order_by(Lead.criado_em.desc()).limit(LIMITE))
