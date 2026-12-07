"""Lojas virtuais: cadastro (Configurações › Lojas virtuais) e o que fazer com cada pedido.
Pedido novo vira oportunidade na etapa escolhida; pago vira venda ganha; cancelado vira perdida.
O cliente da loja vira contato (achado pelo e-mail ou telefone).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from sqlalchemy import delete, func, select

from vantia.config import config
from vantia.modelos import (
    Contato,
    Loja,
    LojaEvento,
    LojaEventoResultado,
    LojaPlataforma,
    Oportunidade,
    OportunidadeStatus,
    Usuario,
)
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.comum import referencias
from vantia.modulos.empresa import servico as empresas
from vantia.modulos.loja import pedidos
from vantia.modulos.loja.pedidos import Pedido
from vantia.nucleo import seguranca
from vantia.nucleo.comum import Req, buscar, ref
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido
from vantia.nucleo.eventos import publicar

_NOMES = {LojaPlataforma.SHOPIFY: "Shopify", LojaPlataforma.WOOCOMMERCE: "WooCommerce", LojaPlataforma.NUVEMSHOP: "Nuvemshop"}
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


@dataclass(frozen=True)
class Config:
    """Segredos da loja (cifrados). segredo = chave do webhook; token e loja_id só na Nuvemshop."""

    segredo: str | None
    token: str | None
    loja_id: str | None


class LojaReq(Req):
    plataforma: str | None = None
    nome: str | None = None
    segredo: str | None = None
    token: str | None = None
    loja_id: str | None = None
    etapa_id: int | None = None
    responsavel_id: int | None = None
    ganhar_quando_pago: bool | None = None
    ativo: bool | None = None


# ---------------------------------------------------------------- cadastro


def listar() -> list[dict]:
    return [dto(x) for x in db().execute(select(Loja).order_by(Loja.criado_em)).scalars()]


def criar(r: LojaReq) -> dict:
    if r.plataforma is None:
        raise invalido("Escolha a plataforma.")
    try:
        plataforma = LojaPlataforma[r.plataforma]
    except KeyError:
        raise invalido("Dados inválidos.") from None
    # A chave é a parte secreta do endereço do webhook.
    x = Loja(plataforma=plataforma, chave=seguranca.aleatorio(24), criado_por=referencias.eu_usuario())
    _preencher(x, r, None)
    db().add(x)
    db().flush()
    anotar("LOJA", f"Ligou a loja {x.nome} ({x.plataforma})")
    return dto(x)


def atualizar(id_: int, r: LojaReq) -> dict:
    x = buscar(Loja, id_, "Loja")
    _preencher(x, r, config_da(x))
    if r.ativo is not None:
        x.ativo = r.ativo
    anotar("LOJA", f"Alterou a loja {x.nome}")
    return dto(x)


def excluir(id_: int) -> None:
    x = buscar(Loja, id_, "Loja")
    anotar("LOJA", f"Removeu a loja {x.nome}")
    db().execute(delete(LojaEvento).where(LojaEvento.loja_id == x.id))
    db().delete(x)


def _manter(novo: str | None, atual: str | None) -> str | None:
    """Segredo em branco na edição = fica o que já estava."""
    return atual if novo is None or not novo.strip() else novo.strip()


def _preencher(x: Loja, r: LojaReq, atual: Config | None) -> None:
    nome = None if r.nome is None or not r.nome.strip() else r.nome.strip()
    if nome is None:
        raise invalido("Dê um nome para a loja.")
    x.nome = nome[:80]
    segredo = _manter(r.segredo, None if atual is None else atual.segredo)
    if segredo is None:
        raise invalido("Informe o Client Secret do app da Nuvemshop." if x.plataforma == LojaPlataforma.NUVEMSHOP
                       else "Informe o segredo do webhook (a chave de assinatura que a plataforma mostra).")
    token = _manter(r.token, None if atual is None else atual.token)
    loja_id = _manter(r.loja_id, None if atual is None else atual.loja_id)
    if x.plataforma == LojaPlataforma.NUVEMSHOP and (token is None or loja_id is None):
        raise invalido("Na Nuvemshop, informe também o token de acesso e o ID da loja.")
    x.config = seguranca.cifrar(json.dumps({"segredo": segredo, "token": token, "lojaId": loja_id}, ensure_ascii=False))
    x.etapa = None if r.etapa_id is None else referencias.etapa(r.etapa_id)
    x.responsavel = None if r.responsavel_id is None else referencias.responsavel(r.responsavel_id)
    x.ganhar_quando_pago = r.ganhar_quando_pago is None or r.ganhar_quando_pago


def config_da(x: Loja) -> Config | None:
    if x.config is None:
        return None
    try:
        c = json.loads(seguranca.decifrar(x.config))
        return Config(c.get("segredo"), c.get("token"), c.get("lojaId"))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("Configuração da loja ilegível.") from e


def dto(x: Loja) -> dict:
    """O segredo nunca volta inteiro: só o final, para a pessoa reconhecer qual é."""
    c = config_da(x)
    s = None if c is None else c.segredo
    eventos = db().execute(select(LojaEvento).where(LojaEvento.loja_id == x.id)
                           .order_by(LojaEvento.recebido_em.desc(), LojaEvento.id.desc()).limit(8)).scalars()
    return {
        "id": x.id, "plataforma": x.plataforma, "nome": x.nome, "ativo": x.ativo,
        "webhookUrl": config().url_publica.rstrip("/") + "/api/publico/lojas/" + x.chave,
        "etapa": ref(x.etapa), "responsavel": ref(x.responsavel), "ganharQuandoPago": x.ganhar_quando_pago,
        "pedidos": x.pedidos, "ultimoPedidoEm": x.ultimo_pedido_em, "lojaId": None if c is None else c.loja_id,
        "segredoFinal": None if s is None else "••••" + s[-4:], "temToken": c is not None and c.token is not None,
        "eventos": [{"recebidoEm": e.recebido_em, "pedido": e.pedido, "evento": e.evento, "resultado": e.resultado,
                     "detalhe": e.detalhe, "oportunidadeId": e.oportunidade_id} for e in eventos],
    }


# ---------------------------------------------------------------- pedido recebido
# (já na empresa da loja, como quem a cadastrou)


def processar(loja_id: int, p: Pedido, evento: str | None) -> LojaEvento:
    from vantia.modulos.oportunidade import servico as oportunidades

    x = buscar(Loja, loja_id, "Loja")
    codigo = f"loja{x.id}:{p.id}"
    o = db().execute(select(Oportunidade).where(Oportunidade.codigo_externo == codigo)).scalars().first()
    if o is None:
        if p.situacao == pedidos.CANCELADO:
            return _registrar(x, p, evento, LojaEventoResultado.IGNORADO, "Pedido já chegou cancelado.", None)
        c = _contato(p, x)
        dono = x.responsavel or _rodizio(x, p) or x.criado_por
        tipo = next((t for t in empresas.personalizacao().get("tipos") or () if t.lower() == "loja virtual"), None)
        produto = _corta(p.itens[0].nome, 120) if p.itens else None
        titulo = _corta(f"Pedido {p.numero}" + (f" · {p.cliente}" if p.cliente is not None else ""), 160)
        criada = oportunidades.criar(oportunidades.OportunidadeReq(**{
            "titulo": titulo, "valor": p.total, "etapa_id": x.etapa_id, "contato_id": None if c is None else c.id,
            "responsavel_id": dono.id, "origem": _NOMES[x.plataforma], "codigo_externo": codigo, "produto": produto,
            "tipo": tipo, "extras": {}}))
        o = buscar(Oportunidade, criada["id"], "Oportunidade")
        if p.itens:
            oportunidades.registrar(o, _corta("Itens do pedido: " + p.resumo_itens(), 390))
        x.contar_pedido()
        res = LojaEventoResultado.CRIADA
    else:
        res = LojaEventoResultado.ATUALIZADA
    if p.situacao == pedidos.PAGO and o.status == OportunidadeStatus.ABERTA and x.ganhar_quando_pago:
        oportunidades.ganhar(o.id)
        res = LojaEventoResultado.GANHA
    elif p.situacao == pedidos.CANCELADO and o.status != OportunidadeStatus.PERDIDA:
        if o.status == OportunidadeStatus.GANHA:
            oportunidades.reabrir(o.id)
        oportunidades.perder_importada(o.id, "Pedido cancelado")
        res = LojaEventoResultado.PERDIDA
    detalhe = ("" if p.cliente is None else p.cliente + " · ") + "R$ " + format(p.total, "f").replace(".", ",")
    return _registrar(x, p, evento, res, detalhe, o)


def _registrar(x: Loja, p: Pedido, evento: str | None, res: LojaEventoResultado, detalhe: str,
               o: Oportunidade | None) -> LojaEvento:
    e = LojaEvento(loja_id=x.id, pedido=p.numero, evento=evento, resultado=res, detalhe=detalhe,
                   oportunidade_id=None if o is None else o.id)
    db().add(e)
    db().flush()
    publicar("pedido.recebido", {
        "id": e.id, "lojaId": x.id, "loja": x.nome, "plataforma": x.plataforma, "pedido": p.numero, "pedidoId": p.id,
        "situacao": p.situacao, "resultado": res, "total": p.total, "cliente": p.cliente, "email": p.email,
        "oportunidadeId": None if o is None else o.id,
    }, responsavel_id=None if o is None else o.responsavel_id)
    return e


def registrar_erro(loja_id: int, pedido: str | None, evento: str | None, erro: str | None) -> None:
    db().add(LojaEvento(loja_id=loja_id, pedido=pedido, evento=evento, resultado=LojaEventoResultado.ERRO, detalhe=erro))
    db().flush()


def _rodizio(x: Loja, p: Pedido) -> Usuario | None:
    """Sem responsável fixo na loja, o pedido entra no rodízio de leads (origem = a plataforma)."""
    from vantia.modulos.distribuicao.servico import escolher

    return escolher(_NOMES[x.plataforma], None, p.resumo_itens())


def _contato(p: Pedido, x: Loja) -> Contato | None:
    from vantia.modulos.canal import telefones
    from vantia.modulos.contato import servico as contatos

    if p.email is not None:
        achado = db().execute(select(Contato).where(func.lower(Contato.email) == p.email.lower())).scalars().first()
        if achado is not None:
            return achado
    if p.telefone is not None and len(telefones.final8(p.telefone)) == 8:
        # O banco pré-filtra pelos 8 últimos dígitos; o número exato é conferido aqui.
        for c in db().execute(select(Contato).where(Contato.busca_telefones.like(f"%{telefones.final8(p.telefone)}%"))).scalars():
            if telefones.mesmo(c.celular, p.telefone) or telefones.mesmo(c.telefone, p.telefone):
                return c
    if p.cliente is None and p.email is None:
        return None
    email = _corta(p.email, 160) if p.email is not None and _EMAIL.fullmatch(p.email) else None
    novo = contatos.criar(contatos.ContatoReq(**{
        "nome": _corta(p.cliente if p.cliente is not None else p.email, 120), "email": email,
        "observacoes": f"Cliente da loja {x.nome}", "celular": _corta(p.telefone, 30), "extras": {}}))
    return buscar(Contato, novo["id"])


def _corta(s: str | None, maximo: int) -> str | None:
    return s if s is None or len(s) <= maximo else s[:maximo]
