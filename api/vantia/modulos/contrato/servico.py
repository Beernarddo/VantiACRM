"""Contratos do cliente: o que cada organização TEM contratado (produto, valor mensal, prazo, renovação).

Acesso: o mesmo do cadastro e do pós-venda da ficha (organizacao/permissao.py): o responsável pelo
cliente, a gestão dele (administrador, gestor sem time, ou o gestor do time do responsável) ou qualquer
um quando o cliente ainda não tem responsável. Quem não pode mexer também não vê os contratos (valores
do cliente de outro vendedor, ou de outro time, não aparecem para ele).

`valor_mensal` é o valor mensal TOTAL do contrato (a quantidade é informativa, não multiplica).
"""
from __future__ import annotations

import calendar
import datetime as dt
from decimal import Decimal

from sqlalchemy import func, select, update

from vantia.modelos import Contrato, ContratoStatus, Faturamento, Organizacao, Produto
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.organizacao import permissao
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.comum import Req, exigir, hoje, max_tam, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.eventos import publicar

Status = ContratoStatus
# Vence em até tantos dias: a tela destaca em vermelho (hora de procurar o cliente para renovar).
DIAS_DE_ALERTA = 60
_SEM_ACESSO = "Só o responsável pelo cliente ou o gestor dele mexe nos contratos."


class ContratoReq(Req):
    numero: str | None = None
    produto: str | None = None
    valor_mensal: Decimal | None = None
    valor_instalacao: Decimal | None = None
    quantidade: Decimal | None = None
    data_inicio: dt.date | None = None
    prazo_meses: int | None = None
    renovacao_automatica: bool | None = None
    status: str | None = None
    data_fim: dt.date | None = None
    observacoes: str | None = None


class EncerrarReq(Req):
    """status: ENCERRADO (padrão) ou CANCELADO. dataFim: vazio = hoje."""

    status: str | None = None
    data_fim: dt.date | None = None


def _status(valor: str | None) -> ContratoStatus | None:
    if valor is None:
        return None
    try:
        return Status[valor]
    except KeyError:
        raise invalido("Status inválido (use ATIVO, ENCERRADO ou CANCELADO).") from None


def _dinheiro(v: Decimal | None, msg: str) -> None:
    if v is not None and (not v.is_finite() or v < 0 or not organizacoes.cabe_em_digitos(v, 13, 2)):
        raise invalido(msg)


def validar(r: ContratoReq) -> None:
    exigir(r.produto, "Informe o produto contratado.")
    max_tam(r.produto.strip(), 160, "Nome do produto muito longo.")
    max_tam(r.numero, 60, "Número do contrato muito longo.")
    _dinheiro(r.valor_mensal, "Valor mensal inválido.")
    _dinheiro(r.valor_instalacao, "Valor de instalação inválido.")
    if r.quantidade is not None and (not r.quantidade.is_finite() or r.quantidade <= 0
                                     or not organizacoes.cabe_em_digitos(r.quantidade, 10, 2)):
        raise invalido("Quantidade inválida.")
    if r.prazo_meses is not None and not (1 <= r.prazo_meses <= 600):
        raise invalido("Prazo inválido (em meses, de 1 a 600).")
    max_tam(r.observacoes, 2000, "Observações muito longas.")
    _status(r.status)


# ---------------------------------------------------------------- vencimento


def somar_meses(dia: dt.date, meses: int) -> dt.date:
    """31/01 + 1 mês = 28/02 (ou 29): dia que o mês não tem vira o último dia dele."""
    m = dia.month - 1 + meses
    ano, mes = dia.year + m // 12, m % 12 + 1
    return dt.date(ano, mes, min(dia.day, calendar.monthrange(ano, mes)[1]))


def vencimento(c: Contrato, dia: dt.date | None = None) -> dt.date | None:
    """Quando o contrato ATIVO vence: data_inicio + prazo_meses. Com renovação automática, o fim do
    ciclo em curso (a próxima renovação). None sem início ou prazo, ou se o contrato já acabou."""
    if c.status != Status.ATIVO or c.data_inicio is None or not c.prazo_meses:
        return None
    fim = somar_meses(c.data_inicio, c.prazo_meses)
    if not c.renovacao_automatica:
        return fim
    dia = dia or hoje()
    # Pula direto para perto do ciclo atual (contrato mensal de 10 anos não dá 120 voltas).
    meses = (dia.year - c.data_inicio.year) * 12 + dia.month - c.data_inicio.month
    n = max(1, meses // c.prazo_meses)
    fim = somar_meses(c.data_inicio, c.prazo_meses * n)
    while fim < dia:
        n += 1
        fim = somar_meses(c.data_inicio, c.prazo_meses * n)
    return fim


def dto(c: Contrato, dia: dt.date | None = None) -> dict:
    dia = dia or hoje()
    vence = vencimento(c, dia)
    dias = None if vence is None else (vence - dia).days
    return {"id": c.id, "organizacaoId": c.organizacao_id, "numero": c.numero, "produto": c.produto,
            "produtoId": c.produto_id, "valorMensal": c.valor_mensal, "valorInstalacao": c.valor_instalacao,
            "quantidade": c.quantidade, "dataInicio": c.data_inicio, "prazoMeses": c.prazo_meses,
            "renovacaoAutomatica": c.renovacao_automatica, "status": c.status, "dataFim": c.data_fim,
            "observacoes": c.observacoes, "codigoExterno": c.codigo_externo, "criadoEm": c.criado_em,
            "vencimento": vence, "diasParaVencer": dias,
            # Só vence de verdade quem não renova sozinho; "alerta" é o vermelho da tela.
            "vencido": dias is not None and dias < 0,
            "alerta": dias is not None and dias < DIAS_DE_ALERTA and not c.renovacao_automatica}


# ---------------------------------------------------------------- acesso


def _cliente(id_: int | None) -> Organizacao:
    o = db().get(Organizacao, id_) if id_ is not None else None
    if o is None:
        raise NegocioException(404, "Cliente não encontrado.")
    return o


def pode_mexer(o: Organizacao) -> bool:
    """A mesma regra do cadastro: o responsável, a gestão dele, ou cliente ainda sem responsável."""
    return permissao.pode_editar(o)


def _exigir_acesso(o: Organizacao) -> None:
    if not pode_mexer(o):
        raise NegocioException(403, _SEM_ACESSO)


def _buscar(id_: int) -> tuple[Contrato, Organizacao]:
    c = db().get(Contrato, id_)
    if c is None:
        raise NegocioException.nao_encontrado("Contrato")
    o = _cliente(c.organizacao_id)
    # Contrato do cliente de outro vendedor responde como inexistente (igual a registro fora do escopo).
    if not pode_mexer(o):
        raise NegocioException.nao_encontrado("Contrato")
    return c, o


# ---------------------------------------------------------------- consulta


def da_organizacao(organizacao_id: int) -> dict:
    """Contratos do cliente (ativos primeiro, o que vence antes em cima) e os totais do topo do bloco."""
    o = _cliente(organizacao_id)
    if not pode_mexer(o):
        # A ficha é base comum (todos abrem); o bloco de contratos fica vazio para quem não é do cliente.
        return {"podeVer": False, "podeEditar": False, "itens": [], "totais": None}
    dia = hoje()
    todos = db().execute(select(Contrato).where(Contrato.organizacao_id == organizacao_id)).scalars().all()
    itens = [dto(c, dia) for c in todos]
    itens.sort(key=lambda i: (i["status"] != Status.ATIVO, i["vencimento"] or dt.date.max,
                              -(i["dataFim"] or dt.date.min).toordinal(), i["produto"].lower(), i["id"]))
    ativos = [i for i in itens if i["status"] == Status.ATIVO]
    vencimentos = [i["vencimento"] for i in ativos if i["vencimento"] is not None]
    return {"podeVer": True, "podeEditar": True, "itens": itens,
            "totais": {"total": len(itens), "ativos": len(ativos),
                       "valorMensalAtivo": sum((i["valorMensal"] for i in ativos), Decimal(0)),
                       "proximoVencimento": min(vencimentos, default=None),
                       "vencidos": sum(1 for i in ativos if i["vencido"]),
                       "emAlerta": sum(1 for i in ativos if i["alerta"])}}


def resumir_na_carteira(itens: list[dict]) -> None:
    """Acrescenta a cada cliente da página da Carteira `contratosAtivos` e `valorMensalContratos`
    (uma consulta agrupada para a página toda). None para quem não pode ver os contratos do cliente."""
    ids = [i["id"] for i in itens]
    totais = {} if not ids else {oid: (n, valor) for oid, n, valor in db().execute(
        select(Contrato.organizacao_id, func.count(), func.coalesce(func.sum(Contrato.valor_mensal), 0))
        .where(Contrato.organizacao_id.in_(ids), Contrato.status == Status.ATIVO)
        .group_by(Contrato.organizacao_id))}
    for i in itens:
        responsavel_id = None if i.get("responsavel") is None else i["responsavel"]["id"]
        if permissao.pode_por_responsavel(responsavel_id):
            i["contratosAtivos"], i["valorMensalContratos"] = totais.get(i["id"], (0, Decimal(0)))
        else:
            i["contratosAtivos"] = i["valorMensalContratos"] = None


# ---------------------------------------------------------------- cadastro


def criar(organizacao_id: int, r: ContratoReq, *, codigo_externo: str | None = None) -> dict:
    o = _cliente(organizacao_id)
    _exigir_acesso(o)
    c = Contrato(organizacao_id=o.id, produto=r.produto.strip(), codigo_externo=codigo_externo)
    _preencher(c, r)
    db().add(c)
    db().flush()
    _refletir_no_cliente(c, o)
    _evento("contrato.criado", c, o)
    if c.status != Status.ATIVO:
        _evento("contrato.encerrado", c, o)
    return dto(c)


def atualizar(id_: int, r: ContratoReq, *, organizacao: Organizacao | None = None) -> dict:
    """`organizacao`: a importação pode trocar o contrato de cliente (o CNPJ mudou no outro sistema)."""
    c, o = _buscar(id_)
    if organizacao is not None and organizacao.id != o.id:
        _exigir_acesso(organizacao)
        c.organizacao_id, o = organizacao.id, organizacao
        # O que este contrato faturou acompanha o contrato para o cliente novo.
        db().execute(update(Faturamento).where(Faturamento.contrato_id == c.id).values(organizacao_id=organizacao.id)
                     .execution_options(synchronize_session=False))
    antes = c.status
    c.produto = r.produto.strip()
    _preencher(c, r)
    db().flush()
    _refletir_no_cliente(c, o)
    encerrou = antes == Status.ATIVO and c.status != Status.ATIVO
    _evento("contrato.encerrado" if encerrou else "contrato.atualizado", c, o)
    return dto(c)


def encerrar(id_: int, r: EncerrarReq) -> dict:
    """Encerra (fim do prazo) ou cancela (o cliente saiu) um contrato ativo."""
    c, o = _buscar(id_)
    alvo = _status(r.status) or Status.ENCERRADO
    if alvo == Status.ATIVO:
        raise invalido("Para reativar, edite o contrato e mude o status para Ativo.")
    if c.status == alvo:
        raise conflito("Este contrato já está " + ("encerrado." if alvo == Status.ENCERRADO else "cancelado."))
    c.status = alvo
    c.data_fim = r.data_fim or c.data_fim or hoje()
    db().flush()
    _evento("contrato.encerrado", c, o)
    return dto(c)


def excluir(id_: int) -> None:
    c, o = _buscar(id_)
    anotar("EXCLUSAO", f"Contrato #{c.id} {c.produto} ({o.nome})")
    dados = _dados(c, o)
    db().delete(c)
    db().flush()
    # Não há "contrato.excluido" no catálogo: para quem integra, o contrato deixou de valer.
    if dados["status"] == Status.ATIVO:
        publicar("contrato.encerrado", {**dados, "excluido": True}, responsavel_id=o.responsavel_id)


def _preencher(c: Contrato, r: ContratoReq) -> None:
    c.numero = texto(r.numero)
    c.valor_mensal = r.valor_mensal if r.valor_mensal is not None else Decimal("0")
    c.valor_instalacao = r.valor_instalacao if r.valor_instalacao is not None else Decimal("0")
    c.quantidade = r.quantidade if r.quantidade is not None else Decimal("1")
    c.data_inicio = r.data_inicio
    c.prazo_meses = r.prazo_meses
    c.renovacao_automatica = bool(r.renovacao_automatica)
    c.observacoes = texto(r.observacoes)
    c.status = _status(r.status) or c.status or Status.ATIVO
    # Contrato que acabou tem data de fim (hoje, se não disserem); contrato ativo não tem.
    c.data_fim = None if c.status == Status.ATIVO else (r.data_fim or c.data_fim or hoje())
    c.produto_id = _do_portfolio(c.produto)


def _do_portfolio(nome: str) -> int | None:
    """Liga ao produto do Portfólio quando o nome é o mesmo (sem diferenciar maiúsculas)."""
    return db().execute(select(Produto.id).where(func.lower(Produto.nome) == nome.strip().lower())
                        .order_by(Produto.ativo.desc(), Produto.id).limit(1)).scalar_one_or_none()


def _refletir_no_cliente(c: Contrato, o: Organizacao) -> None:
    """Quem tem contrato ativo é cliente; e é cliente desde o contrato mais antigo."""
    if c.status == Status.ATIVO:
        organizacoes.marcar_como_cliente(o)
    ajustar_cliente_desde(o)


def ajustar_cliente_desde(o: Organizacao) -> None:
    """"Cliente desde" recua para a menor data de início dos contratos (nunca avança sozinho)."""
    if o.situacao != Organizacao.Situacao.CLIENTE:
        return
    menor = db().execute(select(func.min(Contrato.data_inicio)).where(Contrato.organizacao_id == o.id)).scalar_one()
    if menor is not None and (o.cliente_desde is None or menor < o.cliente_desde):
        o.cliente_desde = menor
        db().flush()


def _dados(c: Contrato, o: Organizacao) -> dict:
    return {"id": c.id, "organizacaoId": o.id, "organizacao": o.nome, "numero": c.numero, "produto": c.produto,
            "valorMensal": c.valor_mensal, "status": c.status, "dataInicio": c.data_inicio, "dataFim": c.data_fim,
            "vencimento": vencimento(c), "codigoExterno": c.codigo_externo, "responsavelId": o.responsavel_id}


def _evento(tipo: str, c: Contrato, o: Organizacao) -> None:
    # O dono do evento é o responsável pelo CLIENTE (contrato não tem responsável próprio).
    publicar(tipo, _dados(c, o), responsavel_id=o.responsavel_id)
