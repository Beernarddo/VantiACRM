"""Peças comuns a todos os modelos: enum gravado como texto e valores padrão já na criação do objeto."""
from __future__ import annotations

import enum
import re

from sqlalchemy import Enum as SAEnum
from sqlalchemy import event
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import mapped_column, object_session

from vantia.nucleo.db import Base


class EnumTexto(str, enum.Enum):
    """Enum gravado no banco pelo NOME (como o @Enumerated(EnumType.STRING) do Java).

    É também `str`: compara com texto (`Papel.ADMIN == "ADMIN"`) e sai como texto no JSON.
    """

    def __str__(self) -> str:  # f"{papel}" dá "ADMIN", não "Papel.ADMIN"
        return self.name


def coluna_enum(tipo: type[enum.Enum], tamanho: int, **kw):
    """Coluna VARCHAR(tamanho) que guarda o NOME do enum. Sem tipo enum nativo e sem constraint no banco."""
    return mapped_column(SAEnum(tipo, native_enum=False, length=tamanho, create_constraint=False, values_callable=None), **kw)


_NAO_DIGITO = re.compile(r"[^0-9]")
_NAO_DIGITO_NEM_ESPACO = re.compile(r"[^0-9 ]")


def so_digitos_ou_vazio(s: str | None) -> str | None:
    """O `replaceAll("\\\\D", "")` do Java: None continua None; texto sem dígito vira "" (não None)."""
    return None if s is None else _NAO_DIGITO.sub("", s)


def digitos_e_espacos(s: str) -> str:
    return _NAO_DIGITO_NEM_ESPACO.sub("", s)


def cortar(s: str | None, maximo: int) -> str | None:
    """Corta o texto no tamanho da coluna (o Java fazia isso no construtor)."""
    return s if s is None or len(s) <= maximo else s[:maximo]


def foi_alterado(alvo) -> bool:
    """Dentro de "before_update": True só quando alguma COLUNA mudou (é quando o @PreUpdate do Java rodava)."""
    sessao = object_session(alvo)
    return sessao is None or sessao.is_modified(alvo, include_collections=False)


@event.listens_for(Base, "init", propagate=True)
def _padroes_ao_criar(alvo, args, kwargs):
    """Aplica os valores padrão das colunas JÁ na criação do objeto (antes dos argumentos informados).

    No Java os campos nasciam preenchidos (`ativo = true`, `criadoEm = LocalDateTime.now()`, `status = NOVO`)
    e os serviços leem esses valores antes de gravar. No SQLAlchemy o `default=` da coluna só entra no
    INSERT; aqui antecipamos, para `Lead(...).status` já ser NOVO. O empresa_id fica de fora: quem o
    define é a transação, na hora de gravar (ver nucleo/db.py).
    """
    for attr in sa_inspect(type(alvo)).column_attrs:
        if attr.key == "empresa_id" or attr.key in kwargs:
            continue
        padrao = attr.columns[0].default
        if padrao is None:
            continue
        if padrao.is_scalar:
            setattr(alvo, attr.key, padrao.arg)
        elif padrao.is_callable:
            setattr(alvo, attr.key, padrao.arg(None))
