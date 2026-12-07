"""Contatos (/api/contatos) e a entrada por integração (/api/integracao/v1/contatos, com chave de API)."""
from vantia.modulos.contato import recebimento, servico
from vantia.modulos.contato.recebimento import ContatoEntrada
from vantia.modulos.contato.servico import ContatoReq
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/contatos")
# Mesmo prefixo da API de integração (como as rotas de contratos, que ficam no módulo de contrato).
integracao = Rotas("/api/integracao/v1", acesso="integracao", etiqueta="integracao")

MAXIMO_POR_CHAMADA = 500


@r.get("")
def pesquisar(q: str | None = None, pagina: int | None = None):
    return servico.pesquisar(q, pagina)


@r.get("/{id}")
def detalhe(id: int):
    return servico.detalhe(id)


@r.post("", status=201)
def criar(req: ContatoReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: ContatoReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)


@integracao.post("/contatos")
def receber(itens: list[ContatoEntrada | None]):
    """Cria ou atualiza as pessoas de contato dos clientes (pelo `codigoExterno`, pelo nome ou pelo
    telefone dentro da mesma empresa). Um item com erro não desfaz os outros."""
    if len(itens) > MAXIMO_POR_CHAMADA:
        raise invalido(f"Máximo de {MAXIMO_POR_CHAMADA} registros por chamada. Divida em lotes.")
    return recebimento.contatos(itens, [], 1)
