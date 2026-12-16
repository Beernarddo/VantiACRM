"""Planos e o que cada conta pode usar (plano + extras, limite de usuários). SQL direto: é consultado
a cada requisição (com cache de 30 s) e alterado pelo Console Vantia, fora de qualquer empresa.
"""
from __future__ import annotations

import datetime as dt
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from vantia.modulos.plano.modulo import Modulo
from vantia.nucleo.comum import Req, agora
from vantia.nucleo.db import SISTEMA, como_sistema, db, empresa_atual
from vantia.nucleo.erros import NegocioException, conflito, invalido

__all__ = ["Modulo", "Liberado", "PlanoReq", "liberado", "esquecer", "plano_padrao", "planos", "criar", "atualizar",
           "definir_conta", "precos_modulos", "definir_preco_modulo", "preco"]


class PlanoReq(Req):
    nome: str | None = None
    descricao: str | None = None
    modulos: list[str] | None = None
    max_usuarios: int | None = None
    ativo: bool | None = None
    preco_mensal: Decimal | None = None


@dataclass(frozen=True)
class Liberado:
    """O que a conta tem: plano, módulos (plano + extras, em ordem alfabética) e limite de usuários
    (None = sem limite). teste_ate = conta em teste grátis até essa data (None = pagante)."""

    plano_id: int | None
    plano: str | None
    modulos: tuple[str, ...]
    extras: tuple[str, ...]
    max_usuarios: int | None
    teste_ate: dt.date | None

    def tem(self, m: Modulo) -> bool:
        return m.chave in self.modulos


_VALIDADE = 30.0
_cache: dict[int, tuple[Liberado, float]] = {}
_trava = threading.Lock()


@contextmanager
def _sessao(empresa_id: int | None = None):
    """A transação corrente quando ela enxerga o que é preciso (SISTEMA ou a própria empresa);
    senão, uma própria como SISTEMA (planos e contas ficam fora das empresas)."""
    atual = empresa_atual()
    if atual == SISTEMA or (empresa_id is not None and atual == empresa_id):
        yield db()
    else:
        with como_sistema() as s:
            yield s


def _lista(csv: str | None) -> list[str]:
    return list(dict.fromkeys(x.strip() for x in (csv or "").split(",") if x.strip()))


def liberado(empresa_id: int) -> Liberado:
    with _trava:
        c = _cache.get(empresa_id)
    if c is not None and c[1] > time.monotonic():
        return c[0]
    with _sessao(empresa_id) as s:
        x = s.execute(text(
            "select e.plano_id, e.modulos_extras, e.max_usuarios, e.teste_ate, p.nome, p.modulos, p.max_usuarios as plano_max "
            "from empresas e left join planos p on p.id = e.plano_id where e.id = :i"), {"i": empresa_id}).mappings().first()
    if x is None:
        r = Liberado(None, None, (), (), None, None)
    else:
        extras = _lista(x["modulos_extras"])
        mods = sorted(set(_lista(x["modulos"])) | set(extras))
        maximo = x["max_usuarios"] if x["max_usuarios"] is not None else x["plano_max"]
        r = Liberado(x["plano_id"], x["nome"], tuple(mods), tuple(extras), maximo, x["teste_ate"])
    with _trava:
        _cache[empresa_id] = (r, time.monotonic() + _VALIDADE)
    return r


def esquecer(empresa_id: int | None = None) -> None:
    """Tira a conta do cache (None = todas). Chamar sempre que plano, extras ou limite mudarem."""
    with _trava:
        if empresa_id is None:
            _cache.clear()
        else:
            _cache.pop(empresa_id, None)


def plano_padrao() -> int | None:
    """Conta nova sem plano escolhido entra no primeiro plano ativo mais barato (Essencial)."""
    with _sessao() as s:
        i = s.execute(text("select id from planos where ativo = true and nome = 'Essencial'")).scalars().first()
        if i is None:
            i = s.execute(text("select id from planos where ativo = true order by id")).scalars().first()
    return i


# ---------------------------------------------------------------- planos (Console)


def planos() -> list[dict]:
    with _sessao() as s:
        linhas = s.execute(text(
            "select p.*, (select count(*) from empresas e where e.plano_id = p.id) as contas "
            "from planos p order by p.ativo desc, p.nome")).mappings().all()
    return [{"id": p["id"], "nome": p["nome"], "descricao": p["descricao"], "modulos": _ordenados(_lista(p["modulos"])),
             "maxUsuarios": p["max_usuarios"], "ativo": p["ativo"], "contas": p["contas"], "precoMensal": p["preco_mensal"]}
            for p in linhas]


def _valores(r: PlanoReq) -> dict:
    return {"n": r.nome.strip(), "d": _vazio(r.descricao), "m": ",".join(_modulos(r.modulos)), "x": _max(r.max_usuarios),
            "a": r.ativo is None or r.ativo, "p": preco(r.preco_mensal)}


def criar(r: PlanoReq | None) -> int:
    _validar(r)
    with _sessao() as s:
        try:
            with s.begin_nested():
                return s.execute(text(
                    "insert into planos (nome, descricao, modulos, max_usuarios, ativo, preco_mensal, criado_em) "
                    "values (:n, :d, :m, :x, :a, :p, :em) returning id"), {**_valores(r), "em": agora()}).scalar_one()
        except IntegrityError:
            raise conflito("Já existe um plano com esse nome.") from None


def atualizar(id_: int, r: PlanoReq | None) -> None:
    _validar(r)
    with _sessao() as s:
        try:
            with s.begin_nested():
                n = s.execute(text(
                    "update planos set nome = :n, descricao = :d, modulos = :m, max_usuarios = :x, ativo = :a, "
                    "preco_mensal = :p where id = :i"), {**_valores(r), "i": id_}).rowcount
        except IntegrityError:
            raise conflito("Já existe um plano com esse nome.") from None
    if n == 0:
        raise NegocioException.nao_encontrado("Plano")
    esquecer(None)


def definir_conta(empresa_id: int, plano_id: int | None, extras: list[str] | None, max_usuarios: int | None) -> None:
    """Plano, extras e limite de uma conta."""
    with _sessao() as s:
        if plano_id is not None and not s.execute(text("select count(*) from planos where id = :i"), {"i": plano_id}).scalar_one():
            raise NegocioException.nao_encontrado("Plano")
        n = s.execute(text("update empresas set plano_id = :p, modulos_extras = :x, max_usuarios = :m where id = :i"),
                      {"p": plano_id, "x": ",".join(_modulos(extras)) if extras else None, "m": _max(max_usuarios),
                       "i": empresa_id}).rowcount
    if n == 0:
        raise NegocioException.nao_encontrado("Conta")
    esquecer(empresa_id)


# ---------------------------------------------------------------- preço dos módulos vendidos como extra


def precos_modulos() -> dict[str, Decimal]:
    with _sessao() as s:
        return {x[0]: x[1] for x in s.execute(text("select modulo, preco_mensal from modulo_precos"))}


def definir_preco_modulo(chave: str, valor: Decimal | None) -> None:
    """valor None = sem preço definido (o extra não entra na receita)."""
    if Modulo.da_chave(chave) is None:
        raise invalido(f"Módulo desconhecido: {chave}")
    p = preco(valor)
    with _sessao() as s:
        s.execute(text("delete from modulo_precos where modulo = :m"), {"m": chave})
        if p is not None:
            s.execute(text("insert into modulo_precos (modulo, preco_mensal) values (:m, :p)"), {"m": chave, "p": p})


def preco(p: Decimal | None) -> Decimal | None:
    if p is None:
        return None
    p = Decimal(str(p))
    if not p.is_finite() or p < 0 or p >= Decimal("1000000"):
        raise invalido("Preço inválido.")
    # O limite vale para o valor que será GRAVADO: 999999,999 arredonda para 1.000.000,00.
    p = p.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if p >= Decimal("1000000"):
        raise invalido("Preço inválido.")
    return p


def _validar(r: PlanoReq | None) -> None:
    if r is None or r.nome is None or not r.nome.strip():
        raise invalido("Dê um nome ao plano.")
    if len(r.nome.strip()) > 60:
        raise invalido("Nome muito longo.")
    if any(c in r.nome for c in "<>") or any(ord(c) < 32 for c in r.nome):
        raise invalido("O nome do plano não pode ter os sinais < e >.")


def _modulos(lista: list[str] | None) -> list[str]:
    for k in lista or ():
        if Modulo.da_chave(k) is None:
            raise invalido(f"Módulo desconhecido: {k}")
    return _ordenados(lista or ())


def _max(m: int | None) -> int | None:
    if m is not None and (m < 1 or m > 10000):
        raise invalido("Limite de usuários inválido.")
    return m


def _ordenados(chaves) -> list[str]:
    """Na ordem em que os módulos são vendidos (a do Modulo), sem repetição."""
    return [m.chave for m in Modulo if m.chave in chaves]


def _vazio(s: str | None) -> str | None:
    return None if s is None or not s.strip() else s.strip()[:300]
