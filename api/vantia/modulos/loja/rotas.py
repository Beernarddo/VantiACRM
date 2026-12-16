"""Lojas virtuais: cadastro (só a sessão de suporte da Vantia) e o webhook público que recebe os pedidos."""

import logging

import anyio.from_thread
from sqlalchemy import select
from starlette.requests import Request
from starlette.responses import Response

from vantia.modelos import Loja, LojaPlataforma
from vantia.modulos.loja import nuvemshop, pedidos, servico
from vantia.modulos.loja.servico import LojaReq
from vantia.nucleo import acesso
from vantia.nucleo.acesso import ADMIN, UsuarioLogado
from vantia.nucleo.db import como_empresa, como_sistema
from vantia.nucleo.erros import NegocioException
from vantia.nucleo.rotas import Rotas

log = logging.getLogger("vantia.loja")

r = Rotas("/api/lojas", papeis=("SUPORTE",), etiqueta="lojas")
r_publico = Rotas("/api/publico/lojas", acesso="publico", etiqueta="lojas")

# Cabeçalho da assinatura e do nome do evento em cada plataforma (a Nuvemshop manda o evento no corpo).
_ASSINATURA = {LojaPlataforma.SHOPIFY: "X-Shopify-Hmac-Sha256", LojaPlataforma.WOOCOMMERCE: "X-WC-Webhook-Signature",
               LojaPlataforma.NUVEMSHOP: "x-linkedstore-hmac-sha256"}
_TOPICO = {LojaPlataforma.SHOPIFY: "X-Shopify-Topic", LojaPlataforma.WOOCOMMERCE: "X-WC-Webhook-Topic"}


@r.get("", suporte=True)
def listar():
    return servico.listar()


@r.post("", status=201, suporte=True)
def criar(req: LojaReq):
    return servico.criar(req)


@r.put("/{id}", suporte=True)
def atualizar(id: int, req: LojaReq):
    return servico.atualizar(id, req)


@r.delete("/{id}", suporte=True)
def excluir(id: int):
    servico.excluir(id)


@r_publico.post("/{chave}")
def receber(chave: str, requisicao_http: Request):
    """Webhook das lojas. Shopify: X-Shopify-Hmac-Sha256 + X-Shopify-Topic. WooCommerce:
    X-WC-Webhook-Signature + X-WC-Webhook-Topic. Nuvemshop: x-linkedstore-hmac-sha256 e o corpo só
    traz o id (o pedido é buscado na API)."""
    # A rota é síncrona (roda numa thread): o corpo cru, que a assinatura cobre, é lido no laço do servidor.
    corpo = anyio.from_thread.run(requisicao_http.body).decode("utf-8", errors="replace")
    with como_sistema() as s:
        x = s.execute(select(Loja).where(Loja.chave == chave)).scalars().first()
        if x is None or not x.ativo:
            return Response(status_code=404)
        criador = x.criado_por  # carrega quem criou (vai virar o "usuário" do processamento)
        cfg = servico.config_da(x)
    # WooCommerce manda um "ping" (webhook_id=...) ao criar o webhook.
    if x.plataforma == LojaPlataforma.WOOCOMMERCE and corpo.startswith("webhook_id="):
        return {"ok": "ping"}
    cabecalho = requisicao_http.headers.get(_ASSINATURA[x.plataforma])
    if cfg is None or not pedidos.assinatura_valida(x.plataforma, cfg.segredo, corpo, cabecalho):
        raise NegocioException(401, "assinatura inválida")

    evento = requisicao_http.headers.get(_TOPICO[x.plataforma]) if x.plataforma in _TOPICO else None
    try:
        j = pedidos.ler_json(corpo)
        if x.plataforma == LojaPlataforma.SHOPIFY:
            pedido = pedidos.shopify(j, evento)
        elif x.plataforma == LojaPlataforma.WOOCOMMERCE:
            pedido = pedidos.woocommerce(j)
        else:
            evento, pedido_id = pedidos.evento_nuvemshop(j)
            pedido = None
            if evento is not None and evento.startswith("order/"):
                pedido = pedidos.nuvemshop(nuvemshop.buscar_pedido(cfg.loja_id, cfg.token, pedido_id))
    except Exception as e:  # noqa: BLE001  aviso ilegível fica registrado na loja, sem pedir reenvio
        _como_loja(x, criador, lambda: servico.registrar_erro(x.id, None, evento, str(e)))
        return {"ok": "erro registrado"}
    if pedido is None:
        return {"ok": "ignorado"}
    # O pedido é gravado com poder de administrador, em nome de quem ligou a loja: só vale enquanto essa
    # pessoa for administrador ativo (a mesma regra da chave de API e das buscas das conexões).
    if not criador.ativo or getattr(criador.papel, "value", criador.papel) != ADMIN:
        motivo = "foi desativado" if not criador.ativo else "não é mais administrador"
        _como_loja(x, criador, lambda: servico.registrar_erro(
            x.id, pedido.numero, None, f"Quem ligou a loja ({criador.nome}) {motivo}. Cadastre a loja de novo."))
        return {"ok": "erro registrado"}
    try:
        _como_loja(x, criador, lambda: servico.processar(x.id, pedido, evento))
    except Exception as e:  # noqa: BLE001  a loja não deve reenviar por um erro nosso: fica registrado
        mensagem = e.mensagem if isinstance(e, NegocioException) else str(e)
        log.warning("Pedido %s da loja %s não processado: %s", pedido.numero, x.id, mensagem)
        _como_loja(x, criador, lambda: servico.registrar_erro(x.id, pedido.numero, evento, mensagem))
    return {"ok": "recebido"}


def _como_loja(x: Loja, criador, acao) -> None:
    """Roda na empresa da loja, como quem a cadastrou (as regras e o histórico são os de sempre)."""
    quem = UsuarioLogado(id=criador.id, empresa_id=x.empresa_id, papel=ADMIN, nome=f"Loja {x.nome}", email=criador.email)
    t = acesso._usuario.set(quem)
    try:
        with como_empresa(x.empresa_id):
            acao()
    finally:
        acesso._usuario.reset(t)
