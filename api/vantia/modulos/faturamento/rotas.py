"""Faturamento mensal por cliente: bloco da ficha (/api/organizacoes/{id}/faturamento), resumo do mês
para o relatório (/api/faturamento/resumo) e a entrada por integração (/api/integracao/v1/faturamento,
com chave de API)."""
from vantia.modulos.faturamento import recebimento, servico
from vantia.modulos.faturamento.recebimento import FaturamentoEntrada
from vantia.modulos.faturamento.servico import LancarReq
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

# Mesmo prefixo das rotas do cliente (como os contratos): o faturamento é parte da ficha.
r_cliente = Rotas("/api/organizacoes", etiqueta="faturamento")
r = Rotas("/api/faturamento")
# Mesmo prefixo da API de integração (como as rotas de contratos e de eventos).
integracao = Rotas("/api/integracao/v1", acesso="integracao", etiqueta="integracao")

MAXIMO_POR_CHAMADA = 500


@r_cliente.get("/{id}/faturamento")
def do_cliente(id: int, meses: int = servico.MESES_PADRAO):
    """Série mensal do cliente (soma dos contratos), comparações, médias e abertura por contrato."""
    return servico.da_organizacao(id, meses)


@r_cliente.put("/{id}/faturamento")
def lancar(id: int, req: LancarReq):
    """{"mes": "2026-07", "valor": 1200.5, "contratoId": 12} — valor nulo apaga; contratoId é opcional."""
    return servico.lancar(id, req)


@r.get("/resumo")
def resumo(mes: str | None = None):
    """Totais do mês e as maiores quedas e altas contra o mês anterior (sem `mes`: o último com dado)."""
    return servico.resumo(mes)


@integracao.post("/faturamento")
def receber(itens: list[FaturamentoEntrada | None]):
    """Grava ou substitui o faturamento de cada cliente no mês. Um item com erro não desfaz os outros."""
    if len(itens) > MAXIMO_POR_CHAMADA:
        raise invalido(f"Máximo de {MAXIMO_POR_CHAMADA} registros por chamada. Divida em lotes.")
    return recebimento.faturamentos(itens, [], 1)
