"""Modelos de mensagem (textos prontos). Todos usam; administrador e gestor cadastram. Variáveis
aceitas no texto: {nome}, {primeiro_nome}, {empresa}, {vendedor}, {minha_empresa}."""
from __future__ import annotations

from sqlalchemy import func, select

from vantia.modelos import ModeloMensagem, ModeloMensagemCanal
from vantia.nucleo.acesso import exigir_gestao
from vantia.nucleo.comum import buscar as buscar_registro
from vantia.nucleo.comum import texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException


def dto(m: ModeloMensagem) -> dict:
    return {"id": m.id, "canal": m.canal, "nome": m.nome, "assunto": m.assunto, "corpo": m.corpo}


def ativos() -> list[ModeloMensagem]:
    return list(db().execute(select(ModeloMensagem).where(ModeloMensagem.ativo.is_(True))
                             .order_by(ModeloMensagem.canal, func.lower(ModeloMensagem.nome))).scalars())


def listar() -> list[dict]:
    return [dto(m) for m in ativos()]


def criar(canal: ModeloMensagemCanal, nome: str, assunto: str | None, corpo: str) -> dict:
    exigir_gestao()
    m = ModeloMensagem(canal=canal)
    _preencher(m, canal, nome, assunto, corpo)
    db().add(m)
    db().flush()
    return dto(m)


def atualizar(id_: int, canal: ModeloMensagemCanal, nome: str, assunto: str | None, corpo: str) -> dict:
    exigir_gestao()
    m = buscar(id_)
    _preencher(m, canal, nome, assunto, corpo)
    return dto(m)


def remover(id_: int) -> None:
    exigir_gestao()
    buscar(id_).ativo = False


def buscar(id_: int) -> ModeloMensagem:
    """Modelo ativo da empresa (removido responde como inexistente)."""
    m = buscar_registro(ModeloMensagem, id_)
    if m is None or not m.ativo:
        raise NegocioException.nao_encontrado("Modelo")
    return m


def _preencher(m: ModeloMensagem, canal: ModeloMensagemCanal, nome: str, assunto: str | None, corpo: str) -> None:
    # O canal do modelo não muda na edição; o da requisição só decide se o assunto vale.
    m.nome = nome.strip()
    m.assunto = texto(assunto) if canal == ModeloMensagemCanal.EMAIL else None
    m.corpo = corpo.strip()
