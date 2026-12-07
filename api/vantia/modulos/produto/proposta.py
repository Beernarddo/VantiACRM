"""Itens da proposta de uma oportunidade e os dados da proposta para imprimir/salvar em PDF (a tela monta o PDF).
Salvar os itens recalcula mensalidade, instalação e valor total (mensalidade x prazo + instalação).
O valor de "instalação" é o que se paga uma vez só: a instalação de um item recorrente ou o preço de um item
de venda avulsa (sem mensalidade). O desconto incide na mensalidade; no item avulso, no valor único."""
from __future__ import annotations

import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from vantia.modelos import ItemOportunidade, Oportunidade, OportunidadeAprovacao, OportunidadeStatus, Produto
from vantia.modulos.empresa import servico as empresas
from vantia.modulos.oportunidade import consultas, inspecao
from vantia.modulos.oportunidade import servico as oportunidades
from vantia.modulos.oportunidade.servico import reais
from vantia.nucleo.acesso import Escopo, eu, exigir_gestao
from vantia.nucleo.comum import Req, agora, buscar, hoje, max_tam, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.eventos import publicar

PRAZO_PADRAO = 12
Aprovacao = OportunidadeAprovacao
_CENTAVO = Decimal("0.01")


class ItemReq(Req):
    produto_id: int | None = None
    descricao: str | None = None
    quantidade: Decimal | None = None
    preco_mensal: Decimal | None = None
    preco_instalacao: Decimal | None = None
    desconto_pct: Decimal | None = None


class ItensReq(Req):
    prazo_meses: int | None = None
    itens: list[ItemReq | None] | None = None


def validar(r: ItensReq) -> None:
    """A validação do corpo que o controller Java fazia (@Valid)."""
    if r.prazo_meses is not None and not 1 <= r.prazo_meses <= 120:
        raise invalido("Prazo de 1 a 120 meses.")
    if r.itens is None or any(i is None for i in r.itens):
        raise invalido("Dados inválidos.")
    if len(r.itens) > 50:
        raise invalido("No máximo 50 itens.")
    for i in r.itens:
        max_tam(i.descricao, 160, "Descrição muito longa.")
        if i.quantidade is None:
            raise invalido("Informe a quantidade.")
        if not i.quantidade.is_finite() or i.quantidade < _CENTAVO:
            raise invalido("Quantidade inválida.")
        for preco in (i.preco_mensal, i.preco_instalacao):
            if preco is not None and not (preco.is_finite() and preco >= 0):
                raise invalido("Preço inválido.")
        if i.desconto_pct is not None and not (i.desconto_pct.is_finite() and 0 <= i.desconto_pct <= 100):
            raise invalido("Desconto de 0 a 100%.")


def _zero(v: Decimal | None) -> Decimal:
    return Decimal("0") if v is None else v


def _pct(v: Decimal) -> str:
    return format(v.normalize(), "f").replace(".", ",") + "%"


def _juntar(a: str | None, b: str | None, sep: str) -> str | None:
    if a is None or not a.strip():
        return b
    if b is None or not b.strip():
        return a
    return a + sep + b


def _da_oportunidade(oportunidade_id: int) -> list[ItemOportunidade]:
    return list(db().execute(select(ItemOportunidade).options(joinedload(ItemOportunidade.produto))
                             .where(ItemOportunidade.oportunidade_id == oportunidade_id)
                             .order_by(ItemOportunidade.ordem, ItemOportunidade.id)).scalars())


def _montar(o: Oportunidade, lista: list[ItemOportunidade]) -> dict:
    mensal = inst = Decimal("0")
    dtos = []
    for i in lista:
        fator = Decimal("1") - (i.desconto_pct / Decimal("100")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        tm = (i.quantidade * i.preco_mensal * fator).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
        # Item de venda avulsa (sem mensalidade): o desconto incide no valor único.
        # Item recorrente: o desconto é só na mensalidade; a instalação entra cheia.
        avulso = i.preco_mensal == 0
        ti = (i.quantidade * i.preco_instalacao * (fator if avulso else 1)).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
        mensal += tm
        inst += ti
        dtos.append({"id": i.id, "produtoId": None if i.produto is None else i.produto.id, "descricao": i.descricao,
                     "quantidade": i.quantidade, "precoMensal": i.preco_mensal, "precoInstalacao": i.preco_instalacao,
                     "descontoPct": i.desconto_pct, "totalMensal": tm, "totalInstalacao": ti})
    prazo = PRAZO_PADRAO if o.prazo_meses is None else o.prazo_meses
    return {"prazoMeses": prazo, "itens": dtos, "mensalidade": mensal, "instalacao": inst, "valorTotal": mensal * prazo + inst}


def _evento(tipo: str, o: Oportunidade, itens: dict | None = None) -> None:
    dados = {"id": o.id, "oportunidadeId": o.id, "titulo": o.titulo, "valor": o.valor, "responsavelId": o.responsavel.id,
             "aprovacao": o.aprovacao_status, "aprovacaoDesconto": o.aprovacao_desconto}
    if itens is not None:
        dados.update(itens=len(itens["itens"]), prazoMeses=itens["prazoMeses"], mensalidade=itens["mensalidade"],
                     instalacao=itens["instalacao"], valorTotal=itens["valorTotal"])
    publicar(tipo, dados, responsavel_id=o.responsavel.id)


def itens(oportunidade_id: int) -> dict:
    o = oportunidades.buscar(oportunidade_id)
    return _montar(o, _da_oportunidade(oportunidade_id))


def salvar(oportunidade_id: int, r: ItensReq) -> dict:
    o = oportunidades.buscar(oportunidade_id)
    if o.status != OportunidadeStatus.ABERTA:
        raise conflito("Oportunidade fechada: reabra para mudar a proposta.")
    preenchidos_antes = oportunidades.preenchidos(o)
    antigos = _da_oportunidade(oportunidade_id)
    for i in antigos:
        db().delete(i)
    db().flush()
    novos: list[ItemOportunidade] = []
    for ordem, i in enumerate(r.itens):
        p = None
        if i.produto_id is not None:
            p = buscar(Produto, i.produto_id)
            if p is None:
                raise invalido("Produto não encontrado.")
        desc = texto(i.descricao)
        if desc is None and p is not None:
            desc = p.nome
        if desc is None:
            raise invalido("Todo item precisa de produto ou descrição.")
        item = ItemOportunidade(
            oportunidade=o, produto=p, descricao=desc, quantidade=i.quantidade,
            preco_mensal=_zero(i.preco_mensal if i.preco_mensal is not None else None if p is None else p.preco_mensal),
            preco_instalacao=_zero(i.preco_instalacao if i.preco_instalacao is not None else None if p is None else p.preco_instalacao),
            desconto_pct=_zero(i.desconto_pct), ordem=ordem)
        db().add(item)
        novos.append(item)
    db().flush()
    o.prazo_meses = PRAZO_PADRAO if r.prazo_meses is None else r.prazo_meses
    montado = _montar(o, novos)
    if novos:
        o.mensalidade = montado["mensalidade"]
        o.instalacao = montado["instalacao"]
        inspecao.valor(o, o.valor, montado["valorTotal"])
        o.valor = montado["valorTotal"]
        if texto(o.produto) is None:
            o.produto = novos[0].descricao[:120]
    oportunidades.registrar(o, f"Atualizou a proposta: {len(novos)} item(ns), {reais(montado['mensalidade'])}"
                               f"/mês por {o.prazo_meses} meses, total {reais(montado['valorTotal'])}.")
    maior = max((_zero(i.desconto_pct) for i in r.itens), default=Decimal("0"))
    _conferir_desconto(o, maior)
    db().flush()
    oportunidades.apos_editar(o, preenchidos_antes)
    _evento("proposta.atualizada" if antigos else "proposta.criada", o, montado)
    return montado


def _conferir_desconto(o: Oportunidade, maior: Decimal) -> None:
    """Desconto acima do limite do papel de quem montou a proposta vira pedido de aprovação.
    Uma aprovação já dada vale enquanto o desconto não passar do aprovado."""
    limite = empresas.limite_desconto(eu().papel)
    precisa = limite is not None and maior > limite
    if not precisa:
        if o.aprovacao_status in (Aprovacao.PENDENTE, Aprovacao.RECUSADA):
            o.aprovacao_status = None
            o.aprovacao_desconto = None
        return
    if o.aprovacao_status == Aprovacao.APROVADA and o.aprovacao_desconto is not None and maior <= o.aprovacao_desconto:
        return
    if o.aprovacao_status == Aprovacao.PENDENTE and o.aprovacao_desconto is not None and maior == o.aprovacao_desconto:
        return
    o.aprovacao_status = Aprovacao.PENDENTE
    o.aprovacao_desconto = maior
    o.aprovacao_por_id = None
    o.aprovacao_em = None
    o.aprovacao_obs = None
    oportunidades.registrar(o, f"Pediu aprovação de desconto de {_pct(maior)} (limite {_pct(limite)}).")


def decidir(oportunidade_id: int, aprovar: bool, observacao: str | None) -> dict:
    """Gestão aprova ou recusa. Gestor só aprova até o próprio limite; acima disso, o administrador."""
    exigir_gestao()
    o = oportunidades.buscar(oportunidade_id)
    if o.aprovacao_status != Aprovacao.PENDENTE:
        raise conflito("Não há desconto aguardando aprovação nesta oportunidade.")
    obs = texto(observacao)
    if obs is not None:
        obs = obs[:300]
    if not aprovar and obs is None:
        raise invalido("Diga o motivo da recusa.")
    meu = empresas.limite_desconto(eu().papel)
    if aprovar and meu is not None and o.aprovacao_desconto > meu:
        raise NegocioException(403, f"Desconto de {_pct(o.aprovacao_desconto)} passa do seu limite ({_pct(meu)}). "
                                    "Só o administrador aprova.")
    o.aprovacao_status = Aprovacao.APROVADA if aprovar else Aprovacao.RECUSADA
    o.aprovacao_por_id = eu().id
    o.aprovacao_em = agora()
    o.aprovacao_obs = obs
    oportunidades.registrar(o, ("Aprovou" if aprovar else "Recusou") + f" o desconto de {_pct(o.aprovacao_desconto)}"
                            + ("." if obs is None else f": {obs}"))
    _evento("proposta.atualizada", o)
    return oportunidades.dto(o)


def pendentes() -> list[dict]:
    """Descontos aguardando aprovação (gestão)."""
    exigir_gestao()
    return [oportunidades.dto(o) for o in consultas.aprovacoes_pendentes(Escopo.visivel())]


def _parte(nome, documento, endereco, telefone, email) -> dict:
    return {"nome": nome, "documento": documento, "endereco": endereco, "telefone": telefone, "email": email}


def proposta(oportunidade_id: int) -> dict:
    o = oportunidades.buscar(oportunidade_id)
    if o.aprovacao_status == Aprovacao.PENDENTE:
        raise conflito(f"Desconto de {_pct(o.aprovacao_desconto)} aguardando aprovação do gestor. "
                       "A proposta sai depois de aprovada.")
    if o.aprovacao_status == Aprovacao.RECUSADA:
        raise conflito("Desconto recusado" + ("" if o.aprovacao_obs is None else f": {o.aprovacao_obs}")
                       + ". Ajuste os itens da proposta.")
    emp = empresas.minha()
    org = o.organizacao
    cliente = None if org is None else _parte(
        org.nome, org.documento, _juntar(org.endereco, _juntar(org.cidade, org.uf, " - "), ", "), org.telefone, org.email)
    dia = hoje()
    return {"numero": o.id, "emissao": dia, "validade": dia + dt.timedelta(days=15), "titulo": o.titulo,
            "fornecedor": _parte(emp["nome"], emp["documento"], None, None, None), "cliente": cliente,
            "contato": None if o.contato is None else o.contato.nome,
            "vendedor": o.responsavel.nome, "vendedorEmail": o.responsavel.email,
            "itens": _montar(o, _da_oportunidade(oportunidade_id)),
            "observacao": "Proposta válida por 15 dias. Valores em reais."}
