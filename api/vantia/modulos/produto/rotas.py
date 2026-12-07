"""Portfólio (produtos), itens/proposta/aprovação de desconto da oportunidade e tabelas de preço."""
from vantia.modulos.produto import proposta as propostas
from vantia.modulos.produto import servico, tabela_preco
from vantia.modulos.produto.proposta import ItensReq
from vantia.modulos.produto.servico import ProdutoReq
from vantia.modulos.produto.tabela_preco import TabelaReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api", etiqueta="produtos")
r_tabelas = Rotas("/api/tabelas-preco")


@r.get("/produtos")
def listar(inativos: bool = False):
    return servico.listar(inativos)


@r.post("/produtos", status=201)
def criar(req: ProdutoReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/produtos/{id}")
def atualizar(id: int, req: ProdutoReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.get("/oportunidades/{id}/itens")
def itens(id: int):
    return propostas.itens(id)


@r.put("/oportunidades/{id}/itens")
def salvar_itens(id: int, req: ItensReq):
    propostas.validar(req)
    return propostas.salvar(id, req)


@r.get("/oportunidades/{id}/proposta")
def proposta(id: int):
    return propostas.proposta(id)


@r.post("/oportunidades/{id}/aprovacao")
def decidir(id: int, corpo: dict):
    """Gestão aprova ou recusa o desconto: {"aprovar": true|false, "observacao": "..."}"""
    obs = corpo.get("observacao")
    return propostas.decidir(id, corpo.get("aprovar") is True, None if obs is None else str(obs))


@r.get("/aprovacoes")
def aprovacoes():
    """Descontos aguardando aprovação (gestão)."""
    return propostas.pendentes()


# ---------------------------------------------------------------- /api/tabelas-preco


@r_tabelas.get("")
def listar_tabelas():
    return tabela_preco.listar()


@r_tabelas.get("/{id}")
def detalhe_tabela(id: int):
    return tabela_preco.detalhe(id)


@r_tabelas.post("", status=201)
def criar_tabela(req: TabelaReq):
    tabela_preco.validar(req)
    return tabela_preco.criar(req)


@r_tabelas.put("/{id}")
def atualizar_tabela(id: int, req: TabelaReq):
    tabela_preco.validar(req)
    return tabela_preco.atualizar(id, req)


@r_tabelas.post("/{id}/duplicar", status=201)
def duplicar_tabela(id: int):
    return tabela_preco.duplicar(id)


@r_tabelas.delete("/{id}", status=204)
def excluir_tabela(id: int):
    tabela_preco.excluir(id)
