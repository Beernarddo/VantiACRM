"""Rodízio de leads. Vale para lead criado sem responsável escolhido por administrador/gestor,
importação e integração (o vendedor que cadastra continua dono do próprio lead). A primeira
regra ativa que bate escolhe a fila; dentro dela, vai para o próximo depois do último que
recebeu, pulando quem estiver desativado.
"""
from __future__ import annotations

import json

from sqlalchemy import select

from vantia.modelos import RegraDistribuicao, RegraDistribuicaoCampo, Usuario
from vantia.nucleo.acesso import Escopo, exigir_gestao
from vantia.nucleo.comum import Req, buscar
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido

MAXIMO = 30


class RegraReq(Req):
    id: int | None = None
    campo: str | None = None
    valor: str | None = None
    usuarios: list[int | None] | None = None
    ativo: bool | None = None


def _todas() -> list[RegraDistribuicao]:
    return list(db().execute(select(RegraDistribuicao).order_by(RegraDistribuicao.ordem, RegraDistribuicao.id)).scalars())


def _ids(texto_json: str | None) -> list[int]:
    try:
        ids = [] if texto_json is None else json.loads(texto_json)
        return [int(i) for i in ids]
    except (ValueError, TypeError):
        return []


def _campo(valor: str | None) -> RegraDistribuicaoCampo | None:
    """Campo desconhecido é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return RegraDistribuicaoCampo[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def listar() -> list[dict]:
    return [{"id": r.id, "campo": r.campo, "valor": r.valor, "usuarios": _ids(r.usuarios),
             "ultimoUsuarioId": r.ultimo_usuario_id, "ativo": r.ativo} for r in _todas()]


def ativo() -> bool:
    return any(r.ativo for r in _todas())


def salvar(lista: list[RegraReq | None] | None) -> list[dict]:
    """Substitui as regras pela lista recebida (a ordem da lista é a ordem de avaliação)."""
    lista = lista or []
    campos = [None if q is None else _campo(q.campo) for q in lista]  # corpo malformado vem antes de tudo
    exigir_gestao()
    if len(lista) > MAXIMO:
        raise invalido(f"No máximo {MAXIMO} regras.")
    atuais = {r.id: r for r in _todas()}
    mantidas: set[int] = set()
    escopo = Escopo.visivel()
    for ordem, (q, campo) in enumerate(zip(lista, campos), start=1):
        if q is None:
            raise invalido("Regra vazia.")
        fila = list(dict.fromkeys(q.usuarios or []))
        if not fila:
            raise invalido("Toda regra precisa de pelo menos uma pessoa na fila.")
        for id_ in fila:
            u = buscar(Usuario, id_)
            if u is None:
                raise invalido("Usuário da fila não encontrado.")
            if not u.ativo:
                raise invalido(f"{u.nome} está desativado.")
            if not escopo.inclui(u.id):
                raise invalido("Use só pessoas da sua equipe.")
        valor = None if q.valor is None or not q.valor.strip() else q.valor.strip()
        if campo is not None and valor is None:
            raise invalido("Informe o valor da condição (ou deixe a regra para qualquer lead).")
        if valor is not None and len(valor) > 80:
            raise invalido("Valor da condição muito longo.")
        if q.id is not None:
            r = atuais.get(q.id)
            if r is None:
                raise invalido("Regra não encontrada. Recarregue a tela.")
            mantidas.add(q.id)
        else:
            r = RegraDistribuicao(ordem=ordem)
        r.ordem = ordem
        r.campo = campo
        r.valor = None if campo is None else valor
        r.usuarios = json.dumps(fila)
        r.ativo = q.ativo is None or q.ativo
        if r.ultimo_usuario_id is not None and r.ultimo_usuario_id not in fila:
            r.ultimo_usuario_id = None
        db().add(r)
    for r in atuais.values():
        if r.id not in mantidas:
            db().delete(r)
    db().flush()
    return listar()


def escolher(origem: str | None, campanha: str | None, interesse: str | None) -> Usuario | None:
    """Escolhe o responsável de um lead novo pelo rodízio. None = nenhuma regra serve."""
    for r in _todas():
        if not r.ativo or not _bate(r, origem, campanha, interesse):
            continue
        fila = _ids(r.usuarios)
        if not fila:
            continue
        inicio = fila.index(r.ultimo_usuario_id) if r.ultimo_usuario_id in fila else -1
        for i in range(1, len(fila) + 1):
            id_ = fila[(inicio + i) % len(fila)]
            u = buscar(Usuario, id_)
            if u is not None and u.ativo:
                r.ultimo_usuario_id = id_
                return u
    return None


def _bate(r: RegraDistribuicao, origem: str | None, campanha: str | None, interesse: str | None) -> bool:
    if r.campo is None:
        return True
    v = {RegraDistribuicaoCampo.ORIGEM: origem, RegraDistribuicaoCampo.CAMPANHA: campanha,
         RegraDistribuicaoCampo.INTERESSE: interesse}[r.campo]
    return v is not None and r.valor.lower() in v.strip().lower()
