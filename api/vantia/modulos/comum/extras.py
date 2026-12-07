"""Lê o JSON de campos personalizados para as respostas da API ({"<id do campo>": valor})."""
from __future__ import annotations

import json


def extras_ler(texto_json: str | None) -> dict:
    if texto_json is None or not texto_json.strip():
        return {}
    try:
        d = json.loads(texto_json)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}
