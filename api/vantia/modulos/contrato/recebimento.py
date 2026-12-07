"""Entrada dos contratos vindos de outro sistema (API de integração): cria ou atualiza pelo
`codigoExterno`, linha a linha, no mesmo padrão de leads e oportunidades (integracao/recebimento.py):
um item com erro não desfaz os outros e campo que não veio mantém o valor atual.
"""
from __future__ import annotations

from sqlalchemy import func, select

from vantia.modelos import Contrato, ContratoStatus, Organizacao
from vantia.modulos.contrato import servico
from vantia.modulos.integracao import texto
from vantia.modulos.integracao.recebimento import (
    ATUALIZADO,
    CRIADO,
    _Entrada,
    _executar,
    _exigir_tamanho,
    _organizacao,
    _resultado,
)
from vantia.modulos.integracao.texto import limpo
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido


class ContratoEntrada(_Entrada):
    """Tudo texto (aceita número e data como vierem); renovacaoAutomatica aceita true/false ou "sim"/"não"."""

    codigo_externo: str | None = None
    empresa: str | None = None
    cnpj: str | None = None
    numero: str | None = None
    produto: str | None = None
    valor_mensal: str | None = None
    valor_instalacao: str | None = None
    quantidade: str | None = None
    data_inicio: str | None = None
    prazo_meses: str | None = None
    renovacao_automatica: bool | str | None = None
    status: str | None = None
    data_fim: str | None = None
    observacoes: str | None = None


def contratos(entrada: list[ContratoEntrada | None] | None, ignoradas: list[str], primeira_linha: int) -> dict:
    _exigir_tamanho(entrada)
    itens = [_executar(primeira_linha + i, None if e is None else e.codigo_externo, lambda e=e: _gravar(e))
             for i, e in enumerate(entrada)]
    return _resultado(itens, ignoradas)


def _gravar(e: ContratoEntrada | None) -> tuple[int, str]:
    if e is None:
        raise invalido("Item vazio.")
    codigo = limpo(e.codigo_externo)
    if codigo is not None and len(codigo) > 80:
        raise invalido("Código externo muito longo.")
    atual = None if codigo is None else db().execute(
        select(Contrato).where(Contrato.codigo_externo == codigo)).scalars().first()

    # Para saber se a empresa foi cadastrada por esta linha (cliente novo entra como CLIENTE).
    maior_id = db().execute(select(func.coalesce(func.max(Organizacao.id), 0))).scalar_one()
    org = _organizacao(e.empresa, e.cnpj, None, None)
    if org is None:
        if atual is None:
            raise invalido("Informe a empresa ou o CNPJ do cliente.")
        org = db().get(Organizacao, atual.organizacao_id)
    numero = limpo(e.numero)
    # Sem código externo, o número do contrato dentro do mesmo cliente evita duplicar no reenvio.
    if atual is None and codigo is None and numero is not None:
        atual = db().execute(select(Contrato).where(Contrato.organizacao_id == org.id, Contrato.numero == numero)
                             .order_by(Contrato.id)).scalars().first()

    def ou(novo, campo: str):
        """Na atualização, campo que não veio mantém o valor atual."""
        return novo if novo is not None or atual is None else getattr(atual, campo)

    status = _status(e.status)
    req = servico.ContratoReq(
        numero=ou(numero, "numero"),
        produto=ou(limpo(e.produto), "produto"),
        valor_mensal=ou(texto.numero(e.valor_mensal, "valorMensal"), "valor_mensal"),
        valor_instalacao=ou(texto.numero(e.valor_instalacao, "valorInstalacao"), "valor_instalacao"),
        quantidade=ou(texto.numero(e.quantidade, "quantidade"), "quantidade"),
        data_inicio=ou(texto.data(e.data_inicio, "dataInicio"), "data_inicio"),
        prazo_meses=ou(_prazo(e.prazo_meses), "prazo_meses"),
        renovacao_automatica=ou(_sim_ou_nao(e.renovacao_automatica), "renovacao_automatica"),
        status=None if status is None else status.name,
        data_fim=ou(texto.data(e.data_fim, "dataFim"), "data_fim"),
        observacoes=ou(limpo(e.observacoes), "observacoes"),
    )
    servico.validar(req)
    if atual is not None:
        id_, acao = servico.atualizar(atual.id, req, organizacao=org)["id"], ATUALIZADO
    else:
        id_, acao = servico.criar(org.id, req, codigo_externo=codigo)["id"], CRIADO
    # Empresa que só existe por causa do contrato é cliente, mesmo que o contrato já tenha acabado.
    if org.id > maior_id:
        organizacoes.marcar_como_cliente(org)
        servico.ajustar_cliente_desde(org)
    return id_, acao


def _status(s: str | None) -> ContratoStatus | None:
    k = texto.chave(s)
    if not k:
        return None
    if k in ("ativo", "ativa", "vigente", "emvigor", "active", "ativado"):
        return ContratoStatus.ATIVO
    if k in ("encerrado", "encerrada", "finalizado", "finalizada", "terminado", "concluido", "vencido", "expirado", "inativo"):
        return ContratoStatus.ENCERRADO
    if k in ("cancelado", "cancelada", "rescindido", "distrato", "canceled", "cancelled", "churn"):
        return ContratoStatus.CANCELADO
    raise invalido(f"Status de contrato desconhecido: {s} (use Ativo, Encerrado ou Cancelado)")


def _prazo(s: str | None) -> int | None:
    """Prazo em meses. Zero = sem prazo (contrato por tempo indeterminado)."""
    n = texto.numero(s, "prazoMeses")
    if n is None or n == 0:
        return None
    if n != n.to_integral_value():
        raise invalido(f'Valor inválido em "prazoMeses": {s} (use meses inteiros)')
    return int(n)


def _sim_ou_nao(v: bool | str | None) -> bool | None:
    if v is None or isinstance(v, bool):
        return v
    k = texto.chave(v)
    if not k:
        return None
    if k in ("sim", "s", "true", "1", "yes", "y", "verdadeiro", "automatica", "x"):
        return True
    if k in ("nao", "n", "false", "0", "no", "falso", "manual"):
        return False
    raise invalido(f'Valor inválido em "renovacaoAutomatica": {v} (use sim ou não)')
