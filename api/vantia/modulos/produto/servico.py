"""Catálogo (Portfólio). Todos veem; administrador e gestor cadastram.
Serviços secundários do pacote: proposta.py (PropostaService) e tabela_preco.py (TabelaPrecoService)."""
from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select

from vantia.modelos import Produto
from vantia.modulos.oportunidade.servico import dinheiro
from vantia.nucleo.acesso import exigir_gestao
from vantia.nucleo.comum import Req, buscar, exigir, max_tam, texto
from vantia.nucleo.db import db


class ProdutoReq(Req):
    codigo: str | None = None
    nome: str | None = None
    descricao: str | None = None
    preco_mensal: Decimal | None = None
    preco_instalacao: Decimal | None = None
    unidade: str | None = None
    ativo: bool | None = None


def validar(r: ProdutoReq) -> None:
    """A validação do corpo que o controller Java fazia (@Valid)."""
    max_tam(r.codigo, 40, "Código muito longo.")
    exigir(r.nome, "Informe o nome do produto.")
    max_tam(r.nome, 120, "Nome muito longo.")
    max_tam(r.descricao, 1000, "Descrição muito longa.")
    dinheiro(r.preco_mensal, "Preço inválido.", "Preço inválido.")
    dinheiro(r.preco_instalacao, "Preço inválido.", "Preço inválido.")
    max_tam(r.unidade, 20, "Unidade muito longa.")


def dto(p: Produto) -> dict:
    return {"id": p.id, "codigo": p.codigo, "nome": p.nome, "descricao": p.descricao, "precoMensal": p.preco_mensal,
            "precoInstalacao": p.preco_instalacao, "unidade": p.unidade, "ativo": p.ativo}


def listar(incluir_inativos: bool = False) -> list[dict]:
    consulta = select(Produto).order_by(Produto.ativo.desc(), func.lower(Produto.nome))
    if not incluir_inativos:
        consulta = consulta.where(Produto.ativo.is_(True))
    return [dto(p) for p in db().execute(consulta).scalars()]


def criar(r: ProdutoReq) -> dict:
    exigir_gestao()
    p = Produto(nome=r.nome.strip())
    _preencher(p, r)
    db().add(p)
    db().flush()
    return dto(p)


def atualizar(id_: int, r: ProdutoReq) -> dict:
    exigir_gestao()
    p = buscar(Produto, id_, "Produto")
    p.nome = r.nome.strip()
    _preencher(p, r)
    return dto(p)


def _preencher(p: Produto, r: ProdutoReq) -> None:
    p.codigo = texto(r.codigo)
    p.descricao = texto(r.descricao)
    p.preco_mensal = r.preco_mensal
    p.preco_instalacao = r.preco_instalacao
    p.unidade = texto(r.unidade)
    if r.ativo is not None:
        p.ativo = r.ativo
