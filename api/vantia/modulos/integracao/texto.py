"""Conversões tolerantes para dados que chegam de fora (planilha brasileira, outro CRM)."""
from __future__ import annotations

import calendar
import datetime as dt
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from vantia.nucleo.erros import invalido


def chave(s: str | None) -> str:
    """ "Razão Social" -> "razaosocial"."""
    if s is None:
        return ""
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.category(c).startswith("M"))
    return re.sub(r"[^a-z0-9]", "", sem_acento.lower())


def limpo(s: str | None) -> str | None:
    if s is None:
        return None
    t = s.strip()
    return t or None


def numero(s: str | None, campo: str) -> Decimal | None:
    """ "R$ 1.200,50", "1200.50", "1,200.50" -> 1200.50."""
    t = limpo(s)
    if t is None:
        return None
    t = re.sub(r"[^0-9,.\-]", "", t)
    if not t:
        return None
    virgula, ponto = t.rfind(","), t.rfind(".")
    if virgula >= 0 and ponto >= 0:
        t = t.replace(".", "").replace(",", ".") if virgula > ponto else t.replace(",", "")
    elif virgula >= 0:
        t = t.replace(".", "").replace(",", ".")
    elif ponto >= 0 and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")  # 1.200 = mil e duzentos
    try:
        if not re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", t):
            raise InvalidOperation
        return Decimal(t)
    except InvalidOperation:
        raise invalido(f'Valor inválido em "{campo}": {s}') from None


# dd/mm/aaaa (dia e mês com 1 ou 2 dígitos), dd/mm/aa, dd-mm-aaaa e dd.mm.aaaa.
_DATAS_BR = (
    (re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})"), 0),
    (re.compile(r"(\d{2})/(\d{2})/(\d{2})"), 2000),
    (re.compile(r"(\d{2})-(\d{2})-(\d{4})"), 0),
    (re.compile(r"(\d{2})\.(\d{2})\.(\d{4})"), 0),
)


def data(s: str | None, campo: str) -> dt.date | None:
    t = limpo(s)
    if t is None:
        return None
    if len(t) > 10 and t[4] == "-":
        t = t[:10]  # 2026-12-01T10:00:00
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
        try:
            return dt.date.fromisoformat(t)
        except ValueError:
            pass
    for padrao, seculo in _DATAS_BR:
        m = padrao.fullmatch(t)
        if m is None:
            continue
        dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3)) + seculo
        if 1 <= mes <= 12 and 1 <= dia <= 31 and ano >= 1:
            # Dia que o mês não tem (31/04) vira o último dia do mês, como o Java fazia.
            return dt.date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))
    raise invalido(f'Data inválida em "{campo}": {s} (use dd/mm/aaaa ou aaaa-mm-dd)')
