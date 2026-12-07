"""Lê o pedido de cada plataforma num formato só, e confere as assinaturas dos webhooks."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from vantia.modelos import LojaPlataforma

NOVO, PAGO, CANCELADO = "NOVO", "PAGO", "CANCELADO"

# Campo que não veio no JSON (diferente de campo que veio com null).
_FALTA: Any = object()


@dataclass(frozen=True)
class Item:
    nome: str
    quantidade: Decimal


@dataclass(frozen=True)
class Pedido:
    id: str
    numero: str
    total: Decimal
    situacao: str
    cliente: str | None
    email: str | None
    telefone: str | None
    itens: list[Item] = field(default_factory=list)

    def resumo_itens(self) -> str:
        return ", ".join(("" if i.quantidade == 1 else f"{format(i.quantidade.normalize(), 'f')}× ") + i.nome for i in self.itens)


def ler_json(corpo: str) -> Any:
    try:
        # Números decimais como Decimal: o total do pedido não pode passar por float.
        return json.loads(corpo, parse_float=Decimal)
    except ValueError:
        raise ValueError("Corpo do aviso não é JSON.") from None


def _campo(no: Any, *caminho: str) -> Any:
    for chave in caminho:
        no = no.get(chave, _FALTA) if isinstance(no, dict) else _FALTA
    return no


def _texto(no: Any, padrao: str = "") -> str:
    """Valor como texto: número e booleano viram texto; ausente ou null vira o padrão."""
    if no is _FALTA or no is None:
        return padrao
    if isinstance(no, str):
        return no
    if isinstance(no, bool):
        return "true" if no else "false"
    if isinstance(no, (int, Decimal)):
        return str(no)
    return ""


def _lista(no: Any) -> list:
    return no if isinstance(no, list) else []


def _decimal(no: Any) -> Decimal:
    t = _texto(no).strip()
    if not t:
        return Decimal(0)
    try:
        d = Decimal(t)
        return d if d.is_finite() else Decimal(0)
    except InvalidOperation:
        return Decimal(0)


def _vazio(s: str | None) -> str | None:
    return None if s is None or not s.strip() or s == "null" else s.strip()


def shopify(o: Any, topico: str | None) -> Pedido:
    """Shopify: total_price, financial_status, cancelled_at, customer, line_items."""
    fin = _texto(_campo(o, "financial_status"))
    cancelado = topico == "orders/cancelled" or _campo(o, "cancelled_at") not in (_FALTA, None) or fin in ("refunded", "voided")
    situacao = CANCELADO if cancelado else PAGO if fin in ("paid", "partially_refunded") else NOVO
    c = _campo(o, "customer")
    nome = (_texto(_campo(c, "first_name")) + " " + _texto(_campo(c, "last_name"))).strip()
    if not nome:
        nome = _texto(_campo(o, "billing_address", "name"))
    itens = [Item(_texto(_campo(i, "title"), _texto(_campo(i, "name"))), _decimal(_campo(i, "quantity")))
             for i in _lista(_campo(o, "line_items"))]
    return Pedido(
        _texto(_campo(o, "id")), _texto(_campo(o, "name"), _texto(_campo(o, "order_number"))), _decimal(_campo(o, "total_price")),
        situacao, _vazio(nome), _vazio(_texto(_campo(c, "email"), _texto(_campo(o, "email")))),
        _vazio(_texto(_campo(c, "phone"), _texto(_campo(o, "phone"), _texto(_campo(o, "billing_address", "phone"))))), itens)


def woocommerce(o: Any) -> Pedido:
    """WooCommerce: status, total, billing, line_items."""
    st = _texto(_campo(o, "status"))
    situacao = PAGO if st in ("processing", "completed") else CANCELADO if st in ("cancelled", "refunded", "failed", "trash") else NOVO
    b = _campo(o, "billing")
    itens = [Item(_texto(_campo(i, "name")), _decimal(_campo(i, "quantity"))) for i in _lista(_campo(o, "line_items"))]
    return Pedido(
        _texto(_campo(o, "id")), "#" + _texto(_campo(o, "number"), _texto(_campo(o, "id"))), _decimal(_campo(o, "total")), situacao,
        _vazio((_texto(_campo(b, "first_name")) + " " + _texto(_campo(b, "last_name"))).strip()),
        _vazio(_texto(_campo(b, "email"))), _vazio(_texto(_campo(b, "phone"))), itens)


def nuvemshop(o: Any) -> Pedido:
    """Nuvemshop (pedido buscado na API): payment_status, status, customer, products."""
    pag = _texto(_campo(o, "payment_status"))
    st = _texto(_campo(o, "status"))
    situacao = CANCELADO if st == "cancelled" or pag in ("voided", "refunded") else PAGO if pag == "paid" else NOVO
    c = _campo(o, "customer")
    itens = [Item(_texto(_campo(i, "name")), _decimal(_campo(i, "quantity"))) for i in _lista(_campo(o, "products"))]
    return Pedido(
        _texto(_campo(o, "id")), "#" + _texto(_campo(o, "number"), _texto(_campo(o, "id"))), _decimal(_campo(o, "total")), situacao,
        _vazio(_texto(_campo(c, "name"), _texto(_campo(o, "contact_name")))),
        _vazio(_texto(_campo(c, "email"), _texto(_campo(o, "contact_email")))),
        _vazio(_texto(_campo(c, "phone"), _texto(_campo(o, "contact_phone")))), itens)


def evento_nuvemshop(aviso: Any) -> tuple[str | None, str]:
    """(evento, id do pedido) do aviso da Nuvemshop, que só traz o id: o pedido é buscado na API."""
    return _texto(_campo(aviso, "event"), None), _texto(_campo(aviso, "id"))


def assinatura_valida(plataforma: LojaPlataforma, segredo: str | None, corpo: str, cabecalho: str | None) -> bool:
    """Shopify e WooCommerce: base64(HMAC-SHA256(segredo, corpo)). Nuvemshop: hexadecimal."""
    if not segredo or not segredo.strip() or not cabecalho or not cabecalho.strip():
        return False
    h = hmac.new(segredo.encode("utf-8"), corpo.encode("utf-8"), hashlib.sha256).digest()
    if plataforma == LojaPlataforma.NUVEMSHOP:
        esperado, recebido = h.hex(), cabecalho.strip().lower()
    else:
        esperado, recebido = base64.b64encode(h).decode(), cabecalho.strip()
    return hmac.compare_digest(esperado.encode("utf-8"), recebido.encode("utf-8"))
