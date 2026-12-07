"""Prospecção > Buscar: procura de uma vez em clientes, leads e contatos, por nome, CNPJ,
e-mail ou telefone (só os dígitos). Serve para não prospectar quem já está na base: mostra
que o lead existe e de quem é, mesmo quando é de outro vendedor (sem abrir o registro).
"""
from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from vantia.modelos import Lead
from vantia.modulos.contato import servico as contatos
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.acesso import eu, ve_tudo
from vantia.nucleo.comum import like, ref
from vantia.nucleo.db import db

LIMITE = 10


def buscar(q: str | None) -> dict:
    termo = "" if q is None else q.strip()
    if len(termo) < 2:
        return {"q": termo, "clientes": [], "leads": [], "contatos": []}
    clientes = organizacoes.pesquisar(organizacoes.Filtro(q=termo), 0)["itens"][:LIMITE]
    pessoas = contatos.pesquisar(termo, 0)["itens"][:LIMITE]
    meu_id, tudo = eu().id, ve_tudo()
    achados = [{"id": l.id, "razaoSocial": l.razao_social, "cnpj": l.cnpj, "contatoNome": l.contato_nome,
                "telefone": l.telefone, "status": l.status, "responsavel": ref(l.responsavel),
                "podeAbrir": tudo or l.responsavel_id == meu_id}
               for l in db().execute(_leads(termo)).scalars()]
    return {"q": termo, "clientes": clientes, "leads": achados, "contatos": pessoas}


def _leads(termo: str):
    """Leads da empresa toda (de propósito sem o escopo do vendedor: é para ele saber que já existe)."""
    q = like(termo)
    digitos = re.sub(r"\D", "", termo)
    ou = [func.lower(Lead.razao_social).like(q),
          func.lower(func.coalesce(Lead.contato_nome, "")).like(q),
          func.lower(func.coalesce(Lead.email, "")).like(q)]
    if len(digitos) >= 3:
        ou.append(func.coalesce(Lead.cnpj, "").like(f"%{digitos}%"))
        ou.append(func.coalesce(Lead.busca_telefone, "").like(f"%{digitos}%"))
    return select(Lead).options(joinedload(Lead.responsavel)).where(or_(*ou)).order_by(Lead.criado_em.desc()).limit(LIMITE)
