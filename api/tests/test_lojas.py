"""Pedidos de Shopify, WooCommerce e Nuvemshop viram oportunidades. (Porte do LojasTest.)"""
import base64
import hashlib
import hmac
from decimal import Decimal

import httpx

from apoio_integracoes import contar, eventos, precisa_de
from vantia.modelos import LojaPlataforma
from vantia.modulos.loja import nuvemshop, pedidos

PEDIDO_SHOPIFY = (
    '{"id":4501,"name":"#1001","total_price":"259.90","financial_status":"pending","cancelled_at":null,'
    '"customer":{"first_name":"Bruna","last_name":"Lima","email":"bruna@cliente.com","phone":"+5511977776666"},'
    '"line_items":[{"title":"Kit presente","quantity":1},{"title":"Cartão","quantity":2}]}')


def _hmac(segredo: str, corpo: str) -> bytes:
    return hmac.new(segredo.encode(), corpo.encode(), hashlib.sha256).digest()


def _b64(segredo: str, corpo: str) -> str:
    return base64.b64encode(_hmac(segredo, corpo)).decode()


def _webhook(cliente, url: str, corpo: str, cab: dict):
    return cliente.post(url, content=corpo.encode(), headers={"Content-Type": "application/json", **cab})


def _caminho(loja: dict) -> str:
    u = loja["webhookUrl"]
    return u[u.index("/api/"):]


def _nuvem_falsa(monkeypatch, chamadas: list | None = None):
    """A API da Nuvemshop de mentira: só conhece o pedido 555 da loja 777, com o token certo."""

    def get(url, headers=None, **kw):
        if chamadas is not None:
            chamadas.append((url, headers))
        ok = headers.get("Authentication") == "bearer tok-nuvem" and url.endswith("/777/orders/555")
        corpo = ('{"id":555,"number":88,"total":"120.50","payment_status":"paid","status":"open",'
                 '"customer":{"name":"Ana Nuvem","email":"ana@nuvem.com","phone":"+55 21 97777-6666"},'
                 '"products":[{"name":"Caneca","quantity":"2"}]}') if ok else "{}"
        return httpx.Response(200 if ok else 404, text=corpo)

    monkeypatch.setattr(nuvemshop.httpx, "get", get)


# ---------------------------------------------------------------- leitura dos pedidos e assinatura


def test_le_o_pedido_de_cada_plataforma():
    p = pedidos.shopify(pedidos.ler_json(PEDIDO_SHOPIFY), "orders/create")
    assert (p.id, p.numero, p.total, p.situacao) == ("4501", "#1001", Decimal("259.90"), pedidos.NOVO)
    assert (p.cliente, p.email, p.telefone) == ("Bruna Lima", "bruna@cliente.com", "+5511977776666")
    assert p.resumo_itens() == "Kit presente, 2× Cartão"
    assert pedidos.shopify(pedidos.ler_json(PEDIDO_SHOPIFY.replace('"pending"', '"paid"')), "orders/paid").situacao == pedidos.PAGO
    assert pedidos.shopify(pedidos.ler_json(PEDIDO_SHOPIFY), "orders/cancelled").situacao == pedidos.CANCELADO
    assert pedidos.shopify(pedidos.ler_json(PEDIDO_SHOPIFY.replace('"pending"', '"refunded"')), None).situacao == pedidos.CANCELADO
    vazio = pedidos.shopify({"id": 1, "order_number": 7, "billing_address": {"name": "Zé", "phone": "11 3333"}}, None)
    assert (vazio.numero, vazio.total, vazio.cliente, vazio.email, vazio.telefone, vazio.itens) == ("7", 0, "Zé", None, "11 3333", [])

    w = pedidos.woocommerce({"id": 9001, "status": "completed", "total": "99.00",
                             "billing": {"first_name": "Carlos", "last_name": "", "email": "", "phone": None},
                             "line_items": [{"name": "Camiseta", "quantity": 3}]})
    assert (w.numero, w.situacao, w.cliente, w.email, w.telefone, w.resumo_itens()) == (
        "#9001", pedidos.PAGO, "Carlos", None, None, "3× Camiseta")
    assert pedidos.woocommerce({"id": 1, "status": "failed", "total": "x"}).situacao == pedidos.CANCELADO
    assert pedidos.woocommerce({"id": 1, "status": "failed", "total": "x"}).total == 0

    n = pedidos.nuvemshop({"id": 5, "number": 88, "total": 120.5, "payment_status": "pending", "contact_name": "Ana"})
    assert (n.numero, n.situacao, n.cliente) == ("#88", pedidos.NOVO, "Ana")
    assert pedidos.nuvemshop({"id": 5, "status": "cancelled", "payment_status": "paid"}).situacao == pedidos.CANCELADO
    assert pedidos.evento_nuvemshop({"event": "order/paid", "id": 555}) == ("order/paid", "555")
    assert pedidos.evento_nuvemshop({"id": 555}) == (None, "555")


def test_assinatura_dos_webhooks():
    corpo = '{"id":1}'
    assert pedidos.assinatura_valida(LojaPlataforma.SHOPIFY, "seg", corpo, _b64("seg", corpo))
    assert pedidos.assinatura_valida(LojaPlataforma.WOOCOMMERCE, "seg", corpo, " " + _b64("seg", corpo) + " ")
    assert pedidos.assinatura_valida(LojaPlataforma.NUVEMSHOP, "seg", corpo, _hmac("seg", corpo).hex().upper())
    assert not pedidos.assinatura_valida(LojaPlataforma.NUVEMSHOP, "seg", corpo, _b64("seg", corpo))
    assert not pedidos.assinatura_valida(LojaPlataforma.SHOPIFY, "outro", corpo, _b64("seg", corpo))
    assert not pedidos.assinatura_valida(LojaPlataforma.SHOPIFY, "seg", corpo + " ", _b64("seg", corpo))
    assert not pedidos.assinatura_valida(LojaPlataforma.SHOPIFY, "seg", corpo, None)
    assert not pedidos.assinatura_valida(LojaPlataforma.SHOPIFY, " ", corpo, _b64(" ", corpo))


# ---------------------------------------------------------------- cadastro


def test_cadastro_de_lojas_e_isolamento(nova_conta):
    a = nova_conta("LojaCad")
    v = a.novo_usuario("VENDEDOR")
    sup = a.suporte()
    base = {"plataforma": "SHOPIFY", "nome": "x", "segredo": "s"}
    assert v.post("/api/lojas", base).status_code == 403
    assert a.post("/api/lojas", base).status_code == 403, "só a sessão de suporte da Vantia"
    assert sup.post("/api/lojas", {"nome": "x", "segredo": "s"}).json() == {"erro": "Escolha a plataforma."}
    assert sup.post("/api/lojas", {**base, "plataforma": "MAGENTO"}).json() == {"erro": "Dados inválidos."}
    assert sup.post("/api/lojas", {**base, "nome": " "}).json() == {"erro": "Dê um nome para a loja."}
    r = sup.post("/api/lojas", {"plataforma": "SHOPIFY", "nome": "Minha Shopify"})
    assert r.status_code == 400 and "segredo do webhook" in r.json()["erro"]
    assert sup.post("/api/lojas", {"plataforma": "NUVEMSHOP", "nome": "N"}).json() == {
        "erro": "Informe o Client Secret do app da Nuvemshop."}
    assert sup.post("/api/lojas", {"plataforma": "NUVEMSHOP", "nome": "N", "segredo": "app"}).json() == {
        "erro": "Na Nuvemshop, informe também o token de acesso e o ID da loja."}
    assert sup.post("/api/lojas", {**base, "etapaId": 999999}).json() == {"erro": "Etapa não encontrada."}

    etapa = a.get("/api/funil/etapas").json()[1]
    r = sup.post("/api/lojas", {"plataforma": "SHOPIFY", "nome": " Minha Shopify ", "segredo": "shpss_segredo",
                                "responsavelId": v.id, "etapaId": etapa["id"]})
    assert r.status_code == 201
    loja = r.json()
    assert loja["nome"] == "Minha Shopify" and loja["plataforma"] == "SHOPIFY" and loja["ativo"] is True
    assert "/api/publico/lojas/" in loja["webhookUrl"] and len(loja["webhookUrl"].rsplit("/", 1)[1]) == 32
    assert loja["etapa"] == {"id": etapa["id"], "nome": etapa["nome"]} and loja["responsavel"]["id"] == v.id
    assert loja["ganharQuandoPago"] is True and loja["pedidos"] == 0 and loja["ultimoPedidoEm"] is None
    assert loja["segredoFinal"] == "••••redo" and loja["temToken"] is False and loja["lojaId"] is None and loja["eventos"] == []
    assert "shpss_segredo" not in sup.get("/api/lojas").text
    assert contar("select count(*) from lojas where config like 'v1:%' and id = :i", i=loja["id"]) == 1, "segredos cifrados"

    # Segredo em branco na edição mantém o que estava; o resto muda.
    r = sup.put(f"/api/lojas/{loja['id']}", {"nome": "Renomeada", "ganharQuandoPago": False, "ativo": False})
    assert r.status_code == 200
    assert (r.json()["nome"], r.json()["segredoFinal"], r.json()["ganharQuandoPago"], r.json()["ativo"]) == (
        "Renomeada", "••••redo", False, False)
    assert r.json()["etapa"] is None and r.json()["responsavel"] is None
    assert sup.put(f"/api/lojas/{loja['id']}", {"nome": "Renomeada", "segredo": "novo-1234"}).json()["segredoFinal"] == "••••1234"

    # Outra empresa não vê nem mexe nas lojas desta.
    b = nova_conta("Outra").suporte()
    assert b.get("/api/lojas").json() == []
    assert b.put(f"/api/lojas/{loja['id']}", {"nome": "x", "segredo": "y"}).status_code == 404
    assert b.delete(f"/api/lojas/{loja['id']}").status_code == 404
    assert sup.delete(f"/api/lojas/{loja['id']}").status_code == 200
    assert sup.get("/api/lojas").json() == []


# ---------------------------------------------------------------- webhook


def test_webhook_confere_a_loja_e_a_assinatura(cliente, conta, monkeypatch):
    sup = conta.suporte()
    loja = sup.post("/api/lojas", {"plataforma": "SHOPIFY", "nome": "Shop", "segredo": "seg"}).json()
    url = _caminho(loja)
    r = _webhook(cliente, "/api/publico/lojas/chave-que-nao-existe", "{}", {})
    assert r.status_code == 404 and r.content == b""
    r = _webhook(cliente, url, PEDIDO_SHOPIFY, {"X-Shopify-Topic": "orders/create"})
    assert r.status_code == 401 and r.json() == {"erro": "assinatura inválida"}
    assert _webhook(cliente, url, PEDIDO_SHOPIFY, {"X-Shopify-Hmac-Sha256": "errada"}).status_code == 401
    # Assinatura de outro corpo não vale.
    assert _webhook(cliente, url, PEDIDO_SHOPIFY + " ", {"X-Shopify-Hmac-Sha256": _b64("seg", PEDIDO_SHOPIFY)}).status_code == 401

    # Corpo assinado mas ilegível: responde 200 (a loja não reenvia) e fica registrado como erro.
    r = _webhook(cliente, url, "isto não é json", {"X-Shopify-Topic": "orders/create",
                                                  "X-Shopify-Hmac-Sha256": _b64("seg", "isto não é json")})
    assert r.status_code == 200 and r.json() == {"ok": "erro registrado"}
    ev = sup.get("/api/lojas").json()[0]["eventos"]
    assert len(ev) == 1 and ev[0]["resultado"] == "ERRO" and ev[0]["detalhe"] == "Corpo do aviso não é JSON."
    assert ev[0]["evento"] == "orders/create" and ev[0]["oportunidadeId"] is None

    # Loja desligada some para a plataforma.
    sup.put(f"/api/lojas/{loja['id']}", {"nome": "Shop", "ativo": False})
    assert _webhook(cliente, url, PEDIDO_SHOPIFY, {"X-Shopify-Hmac-Sha256": _b64("seg", PEDIDO_SHOPIFY)}).status_code == 404

    woo = sup.post("/api/lojas", {"plataforma": "WOOCOMMERCE", "nome": "Woo", "segredo": "wc"}).json()
    r = cliente.post(_caminho(woo), content=b"webhook_id=12", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and r.json() == {"ok": "ping"}

    # Nuvemshop: aviso que não é de pedido é ignorado sem buscar nada na API.
    chamadas = []
    _nuvem_falsa(monkeypatch, chamadas)
    nuvem = sup.post("/api/lojas", {"plataforma": "NUVEMSHOP", "nome": "Nuvem", "segredo": "app-secret",
                                    "token": "tok-nuvem", "lojaId": "777"}).json()
    assert nuvem["temToken"] is True and nuvem["lojaId"] == "777"
    aviso = '{"store_id":777,"event":"app/uninstalled","id":1}'
    r = _webhook(cliente, _caminho(nuvem), aviso, {"x-linkedstore-hmac-sha256": _hmac("app-secret", aviso).hex()})
    assert r.status_code == 200 and r.json() == {"ok": "ignorado"} and chamadas == []
    assert _webhook(cliente, _caminho(nuvem), aviso, {"x-linkedstore-hmac-sha256": _b64("app-secret", aviso)}).status_code == 401
    # Pedido que a Nuvemshop não acha: fica registrado como erro, sem derrubar nada.
    outro = '{"store_id":777,"event":"order/created","id":999}'
    r = _webhook(cliente, _caminho(nuvem), outro, {"x-linkedstore-hmac-sha256": _hmac("app-secret", outro).hex()})
    assert r.status_code == 200 and r.json() == {"ok": "erro registrado"}
    assert chamadas[0][0].endswith("/777/orders/999") and chamadas[0][1]["Authentication"] == "bearer tok-nuvem"
    ev = [x for x in sup.get("/api/lojas").json() if x["id"] == nuvem["id"]][0]["eventos"]
    assert ev[0]["resultado"] == "ERRO" and "404" in ev[0]["detalhe"] and ev[0]["evento"] == "order/created"


def test_shopify_cria_ganha_e_cancela(cliente, nova_conta):
    precisa_de(cliente, "/api/oportunidades", "/api/contatos")
    a = nova_conta("LojaShop")
    v = a.novo_usuario("VENDEDOR")
    sup = a.suporte()
    loja = sup.post("/api/lojas", {"plataforma": "SHOPIFY", "nome": "Minha Shopify", "segredo": "shpss_segredo",
                                   "responsavelId": v.id}).json()
    url = _caminho(loja)
    ass = _b64("shpss_segredo", PEDIDO_SHOPIFY)
    r = _webhook(cliente, url, PEDIDO_SHOPIFY, {"X-Shopify-Topic": "orders/create", "X-Shopify-Hmac-Sha256": ass})
    assert r.status_code == 200 and r.json() == {"ok": "recebido"}
    assert _webhook(cliente, url, PEDIDO_SHOPIFY, {"X-Shopify-Topic": "orders/updated", "X-Shopify-Hmac-Sha256": ass}).status_code == 200

    ops = a.get("/api/oportunidades?q=1001").json()["itens"]
    assert len(ops) == 1
    op = ops[0]
    assert op["titulo"] == "Pedido #1001 · Bruna Lima"
    assert op["valor"] == 259.90
    assert op["origem"] == "Shopify"
    assert op["responsavel"]["id"] == v.id
    assert op["contato"]["nome"] == "Bruna Lima"
    assert op["status"] == "ABERTA"
    assert op["produto"] == "Kit presente" and op["codigoExterno"] == f"loja{loja['id']}:4501"
    detalhe = a.get(f"/api/oportunidades/{op['id']}").json()
    assert "Itens do pedido: Kit presente, 2× Cartão" in str(detalhe["historico"])
    contato = a.get("/api/contatos?q=bruna").json()["itens"][0]
    assert contato["celular"] == "+5511977776666" and contato["observacoes"] == "Cliente da loja Minha Shopify"

    pago = PEDIDO_SHOPIFY.replace('"pending"', '"paid"')
    _webhook(cliente, url, pago, {"X-Shopify-Topic": "orders/paid", "X-Shopify-Hmac-Sha256": _b64("shpss_segredo", pago)})
    assert a.get(f"/api/oportunidades/{op['id']}").json()["oportunidade"]["status"] == "GANHA"

    cancelado = pago.replace('"cancelled_at":null', '"cancelled_at":"2026-12-02T10:00:00-03:00"')
    _webhook(cliente, url, cancelado, {"X-Shopify-Topic": "orders/cancelled",
                                       "X-Shopify-Hmac-Sha256": _b64("shpss_segredo", cancelado)})
    fim = a.get(f"/api/oportunidades/{op['id']}").json()["oportunidade"]
    assert fim["status"] == "PERDIDA"
    assert fim["motivoPerda"] == "Pedido cancelado"

    minha = sup.get("/api/lojas").json()[0]
    assert [e["resultado"] for e in minha["eventos"]] == ["PERDIDA", "GANHA", "ATUALIZADA", "CRIADA"]
    assert minha["eventos"][3] == {**minha["eventos"][3], "pedido": "#1001", "evento": "orders/create",
                                   "detalhe": "Bruna Lima · R$ 259,90", "oportunidadeId": op["id"]}
    assert minha["pedidos"] == 1 and minha["ultimoPedidoEm"] is not None

    # Evento pedido.recebido para as integrações, um por aviso.
    recebidos = eventos(a.empresa_id, "pedido.recebido")
    assert [e["resultado"] for e in recebidos] == ["CRIADA", "ATUALIZADA", "GANHA", "PERDIDA"]
    assert recebidos[0]["pedido"] == "#1001" and recebidos[0]["oportunidadeId"] == op["id"] and recebidos[0]["lojaId"] == loja["id"]
    assert recebidos[0]["plataforma"] == "SHOPIFY" and recebidos[0]["total"] == 259.9

    # Pedido que já chega cancelado não vira oportunidade.
    outro = cancelado.replace("4501", "4502").replace("#1001", "#1002")
    _webhook(cliente, url, outro, {"X-Shopify-Topic": "orders/cancelled", "X-Shopify-Hmac-Sha256": _b64("shpss_segredo", outro)})
    ev = sup.get("/api/lojas").json()[0]["eventos"][0]
    assert ev["resultado"] == "IGNORADO" and ev["detalhe"] == "Pedido já chegou cancelado."
    assert a.get("/api/oportunidades?q=1002").json()["total"] == 0

    # Quem ligou a loja foi desativado: o pedido não entra e o motivo fica na loja.
    outro_admin = a.novo_usuario("ADMIN")
    assert outro_admin.put(f"/api/usuarios/{a.usuario_id}", {"ativo": False}).status_code == 200
    novo = PEDIDO_SHOPIFY.replace("4501", "4503").replace("#1001", "#1003")
    r = _webhook(cliente, url, novo, {"X-Shopify-Topic": "orders/create", "X-Shopify-Hmac-Sha256": _b64("shpss_segredo", novo)})
    assert r.json() == {"ok": "erro registrado"}
    assert contar("select count(*) from loja_eventos where loja_id = :l and resultado = 'ERRO' and detalhe like 'Quem ligou a loja%'",
                  l=loja["id"]) == 1
    assert contar("select count(*) from oportunidades where codigo_externo = :c", c=f"loja{loja['id']}:4503") == 0


def test_woocommerce_e_nuvemshop(cliente, nova_conta, monkeypatch):
    precisa_de(cliente, "/api/oportunidades", "/api/contatos")
    _nuvem_falsa(monkeypatch)
    a = nova_conta("LojaWoo")
    sup = a.suporte()
    contato = a.post("/api/contatos", {"nome": "Carlos Já Cadastrado", "email": "carlos@cliente.com"}).json()["id"]
    por_fone = a.post("/api/contatos", {"nome": "Ana do Telefone", "celular": "(21) 7777-6666"}).json()["id"]
    woo = sup.post("/api/lojas", {"plataforma": "WOOCOMMERCE", "nome": "Woo", "segredo": "wc-segredo",
                                  "ganharQuandoPago": False}).json()
    url = _caminho(woo)
    pedido = ('{"id":9001,"number":"9001","status":"processing","total":"99.00",'
              '"billing":{"first_name":"Carlos","last_name":"Souza","email":"CARLOS@cliente.com","phone":""},'
              '"line_items":[{"name":"Camiseta","quantity":3}]}')
    r = _webhook(cliente, url, pedido, {"X-WC-Webhook-Topic": "order.created", "X-WC-Webhook-Signature": _b64("wc-segredo", pedido)})
    assert r.json() == {"ok": "recebido"}
    op = a.get("/api/oportunidades?q=9001").json()["itens"][0]
    assert op["contato"]["id"] == contato  # achou pelo e-mail, sem duplicar
    assert op["status"] == "ABERTA"  # "ganhar quando pago" desligado
    assert op["responsavel"]["id"] == a.usuario_id, "sem responsável nem rodízio: quem ligou a loja"

    nuvem = sup.post("/api/lojas", {"plataforma": "NUVEMSHOP", "nome": "Nuvem", "segredo": "app-secret",
                                    "token": "tok-nuvem", "lojaId": "777"}).json()
    aviso = '{"store_id":777,"event":"order/paid","id":555}'
    r = _webhook(cliente, _caminho(nuvem), aviso, {"x-linkedstore-hmac-sha256": _hmac("app-secret", aviso).hex()})
    assert r.status_code == 200 and r.json() == {"ok": "recebido"}
    n = a.get("/api/oportunidades", params={"q": "Ana Nuvem"}).json()["itens"][0]
    assert n["titulo"] == "Pedido #88 · Ana Nuvem"
    assert n["valor"] == 120.50
    assert n["status"] == "GANHA"
    assert n["origem"] == "Nuvemshop"
    assert n["contato"]["id"] == por_fone, "achou pelo telefone (com 55 e o 9 a mais), sem duplicar"
    ev = [x for x in sup.get("/api/lojas").json() if x["id"] == nuvem["id"]][0]["eventos"][0]
    assert ev["resultado"] == "GANHA" and ev["evento"] == "order/paid" and ev["detalhe"] == "Ana Nuvem · R$ 120,50"
