"""Cliente da API da Nuvemshop: o aviso dela só traz o id, então o pedido é buscado aqui."""
from __future__ import annotations

from typing import Any

import httpx

from vantia.config import config
from vantia.modulos.loja import pedidos

TEMPO_LIMITE = 15.0


def buscar_pedido(loja_id: str, token: str, pedido_id: str) -> Any:
    """Devolve o JSON do pedido. Lança erro com a explicação se a Nuvemshop não entregar."""
    base = config().nuvemshop_api.rstrip("/")
    r = httpx.get(f"{base}/{loja_id}/orders/{pedido_id}", timeout=TEMPO_LIMITE, follow_redirects=False,
                  headers={"Authentication": f"bearer {token}", "User-Agent": "Vantia CRM (vantia.tech)"})
    if r.status_code >= 300:
        raise RuntimeError(f"Nuvemshop respondeu {r.status_code} ao buscar o pedido {pedido_id}.")
    return pedidos.ler_json(r.text)
