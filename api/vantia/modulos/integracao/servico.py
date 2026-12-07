"""Chaves de API da empresa (Configurações > Integrações).

A chave é `vtk_` + 48 caracteres hexadecimais. Guardamos só o SHA-256 dela: a chave inteira existe
uma única vez, na resposta da criação. Quem confere a chave a cada requisição é a fundação
(`nucleo/rotas.py`, `autenticar_chave`), que também marca o último uso.
"""
from __future__ import annotations

import secrets

from sqlalchemy import func, select

from vantia.modelos import ChaveApi
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.comum.referencias import eu_usuario
from vantia.nucleo import seguranca
from vantia.nucleo.comum import buscar, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito
from vantia.nucleo.rotas import PREFIXO_CHAVE

MAX_ATIVAS = 10


def dto(c: ChaveApi) -> dict:
    return {"id": c.id, "nome": c.nome, "prefixo": c.prefixo, "criadoPor": ref(c.criado_por), "criadoEm": c.criado_em,
            "ultimoUso": c.ultimo_uso, "revogada": c.revogada}


def listar() -> list[dict]:
    return [dto(c) for c in db().execute(
        select(ChaveApi).order_by(ChaveApi.revogada, ChaveApi.criado_em.desc())).scalars()]


def criar(nome: str) -> dict:
    """Devolve {chave, segredo}: a chave inteira só existe nesta resposta."""
    ativas = db().execute(select(func.count()).select_from(ChaveApi).where(ChaveApi.revogada.is_(False))).scalar_one()
    if ativas >= MAX_ATIVAS:
        raise conflito(f"Limite de {MAX_ATIVAS} chaves ativas. Revogue uma antes.")
    segredo = PREFIXO_CHAVE + secrets.token_hex(24)
    # A integração age em nome de quem criou a chave (precisa ser admin ativo).
    c = ChaveApi(nome=nome.strip(), prefixo=segredo[:12], hash=hash_da_chave(segredo), criado_por=eu_usuario())
    db().add(c)
    db().flush()
    anotar("CHAVE_API", f"Criou a chave {c.nome}")
    return {"chave": dto(c), "segredo": segredo}


def revogar(id_: int) -> None:
    c = buscar(ChaveApi, id_)
    if c is None:
        raise NegocioException(404, "Chave não encontrada.")
    c.revogada = True
    anotar("CHAVE_API", f"Revogou a chave {c.nome}")


def hash_da_chave(segredo: str) -> str:
    return seguranca.sha256_hex(segredo)
