"""Contratos do cliente: bloco da ficha (/api/organizacoes/{id}/contratos), cada contrato
(/api/contratos/{id}) e a entrada por integração (/api/integracao/v1/contratos, com chave de API)."""
from vantia.modulos.contrato import recebimento, servico
from vantia.modulos.contrato.recebimento import ContratoEntrada
from vantia.modulos.contrato.servico import ContratoReq, EncerrarReq
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

# Mesmo prefixo das rotas do cliente (o módulo de organizações tem o dele): contratos são parte da ficha.
r_cliente = Rotas("/api/organizacoes", etiqueta="contratos")
r = Rotas("/api/contratos")
# Mesmo prefixo da API de integração (como as rotas de eventos, que ficam no módulo de webhooks).
integracao = Rotas("/api/integracao/v1", acesso="integracao", etiqueta="integracao")

MAXIMO_POR_CHAMADA = 500


@r_cliente.get("/{id}/contratos")
def listar(id: int):
    """Contratos do cliente + totais (ativos, valor mensal ativo, próximo vencimento)."""
    return servico.da_organizacao(id)


@r_cliente.post("/{id}/contratos", status=201)
def criar(id: int, req: ContratoReq):
    servico.validar(req)
    return servico.criar(id, req)


@r.put("/{id}")
def atualizar(id: int, req: ContratoReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.post("/{id}/encerrar")
def encerrar(id: int, req: EncerrarReq):
    """{"status": "ENCERRADO" | "CANCELADO", "dataFim": "2026-12-31"} (os dois opcionais)."""
    return servico.encerrar(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)


@integracao.post("/contratos")
def receber(itens: list[ContratoEntrada | None]):
    """Cria ou atualiza contratos pelo `codigoExterno`. Um item com erro não desfaz os outros."""
    if len(itens) > MAXIMO_POR_CHAMADA:
        raise invalido(f"Máximo de {MAXIMO_POR_CHAMADA} registros por chamada. Divida em lotes.")
    return recebimento.contratos(itens, [], 1)
