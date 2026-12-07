"""Telefones do Brasil como o WhatsApp usa: 55 + DDD + número (o 9 do celular pode vir ou não)."""
from __future__ import annotations

import re

_NAO_DIGITO = re.compile(r"[^0-9]")
_ZEROS_NA_FRENTE = re.compile(r"^0+")


def digitos(s: str | None) -> str:
    return "" if s is None else _NAO_DIGITO.sub("", s)


def para_whatsapp(s: str | None) -> str:
    """Número para mandar à API: com 55 na frente quando vier só DDD + número."""
    d = _ZEROS_NA_FRENTE.sub("", digitos(s))
    if len(d) in (10, 11):
        d = "55" + d
    return d


def mesmo(a: str | None, b: str | None) -> bool:
    """Mesmo telefone? Compara DDD e os 8 últimos dígitos (ignora o 55 e o 9 extra do celular)."""
    x, y = _local(a), _local(b)
    if len(x) < 10 or len(y) < 10:
        return bool(x) and x == y
    return x[:2] == y[:2] and x[-8:] == y[-8:]


def final8(s: str | None) -> str:
    """Últimos 8 dígitos (para pré-filtrar no banco)."""
    return digitos(s)[-8:]


def _local(s: str | None) -> str:
    d = _ZEROS_NA_FRENTE.sub("", digitos(s))
    if len(d) >= 12 and d.startswith("55"):
        d = d[2:]
    return d
