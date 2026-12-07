"""Converte os ids que chegam na requisição em registros, SEMPRE por consulta dentro da empresa
da requisição (o banco filtra). Id de outra empresa responde como inexistente."""
from __future__ import annotations

from vantia.modelos import Contato, Etapa, Organizacao, Usuario
from vantia.nucleo.acesso import Escopo, eu, ve_tudo
from vantia.nucleo.comum import buscar
from vantia.nucleo.erros import invalido


def eu_usuario() -> Usuario:
    u = buscar(Usuario, eu().id)
    if u is None:
        raise RuntimeError("Usuário logado não encontrado")
    return u


def responsavel(id_: int | None) -> Usuario:
    """Responsável por um registro. Vendedor é sempre o responsável pelo que cria; gestor e
    administrador escolhem qualquer usuário ativo (sem escolha = quem está criando)."""
    if id_ is None or not ve_tudo():
        return eu_usuario()
    u = buscar(Usuario, id_)
    if u is None:
        raise invalido("Responsável não encontrado.")
    if not u.ativo:
        raise invalido("O responsável escolhido está desativado.")
    if not Escopo.visivel().inclui(u.id):
        raise invalido("Escolha alguém da sua equipe como responsável.")
    return u


def organizacao(id_: int | None) -> Organizacao | None:
    if id_ is None:
        return None
    o = buscar(Organizacao, id_)
    if o is None:
        raise invalido("Empresa não encontrada.")
    return o


def contato(id_: int | None) -> Contato | None:
    if id_ is None:
        return None
    c = buscar(Contato, id_)
    if c is None:
        raise invalido("Contato não encontrado.")
    return c


def etapa(id_: int | None) -> Etapa:
    if id_ is None:
        raise invalido("Escolha a etapa do funil.")
    e = buscar(Etapa, id_)
    if e is None:
        raise invalido("Etapa não encontrada.")
    return e
