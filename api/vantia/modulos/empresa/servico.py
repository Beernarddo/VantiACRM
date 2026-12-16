"""Dados, personalização e limites de desconto da empresa logada.

A guarda aqui é usar sempre o id da empresa do usuário logado, nunca um id vindo da requisição
(e o banco só entrega a linha da própria empresa).
"""
from __future__ import annotations

import json
import re
from decimal import Decimal

from sqlalchemy import func, select

from vantia.modelos import Empresa, Oportunidade, Papel, Personalizacao, Segmento
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.funil import servico as funil
from vantia.modulos.perda import servico as motivos
from vantia.modulos.plano import servico as planos
from vantia.nucleo.acesso import eu
from sqlalchemy import text as _sql

from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido


def dto(e: Empresa) -> dict:
    """Vai no /api/eu: a tela usa a personalização para montar menu e formulários.
    modulos = o que o plano (+ extras) libera; a tela esconde o resto."""
    lib = planos.liberado(e.id)
    return {"id": e.id, "nome": e.nome, "documento": e.documento, "marca": e.marca, "segmento": e.segmento,
            "personalizacao": ler(e).para_dict(), "plano": lib.plano, "modulos": list(lib.modulos),
            "maxUsuarios": lib.max_usuarios, "testeAte": lib.teste_ate,
            # Para o aviso "a conta passou do limite do plano" (o limite só trava criar e reativar usuário).
            "usuariosAtivos": db().execute(_sql("select count(*) from usuarios where empresa_id = :e and ativo"), {"e": e.id}).scalar_one()}


def ler(e: Empresa) -> Personalizacao:
    if e.personalizacao is None or not e.personalizacao.strip():
        return Personalizacao.padrao()
    try:
        return Personalizacao.de_dict(json.loads(e.personalizacao)).normalizada()
    except Exception:  # noqa: BLE001  JSON antigo ou estragado não trava a tela: volta ao padrão
        return Personalizacao.padrao()


def _gravar(e: Empresa, p: Personalizacao) -> None:
    e.personalizacao = json.dumps(p.normalizada().para_dict(), ensure_ascii=False, separators=(",", ":"))


def aplicar(e: Empresa, s: Segmento) -> None:
    """Põe o modelo do segmento na empresa (menu e campos). Usado também no cadastro, antes de salvar."""
    e.segmento = s.name
    _gravar(e, s.personalizacao)


def _da_empresa_logada() -> Empresa:
    e = db().get(Empresa, eu().empresa_id)
    if e is None:
        raise NegocioException.nao_encontrado("Empresa")
    return e


def personalizacao() -> dict:
    return ler(_da_empresa_logada()).para_dict()


def salvar_personalizacao(p: Personalizacao | None) -> dict:
    if p is None:
        raise invalido("Personalização vazia.")
    e = _da_empresa_logada()
    _gravar(e, p)
    anotar("CONFIGURACAO", "Personalização (menu e campos)")
    return dto(e)


def aplicar_segmento(segmento: str | None, trocar_funil: bool = False) -> dict:
    """Troca o modelo de partida. Menu e campos sempre; etapas e motivos só se pedido e sem oportunidades."""
    s = None if segmento is None or not segmento.strip() else Segmento.de(segmento)
    if s is None:
        raise invalido("Escolha o tipo de negócio.")
    e = _da_empresa_logada()
    if trocar_funil:
        n = db().execute(select(func.count()).select_from(Oportunidade)).scalar_one()
        if n > 0:
            raise conflito(f"Sua conta já tem {n} oportunidade(s), então as etapas do funil não foram trocadas. "
                           "Ajuste-as em Conta e funil ou aplique o modelo sem trocar o funil.")
        funil.salvar([funil.EtapaReq(nome=x.nome, probabilidade=x.probabilidade) for x in s.etapas])
        # Motivo que já existe com o mesmo nome é reaproveitado (o histórico guarda o nome).
        atuais = {m["nome"].lower(): m["id"] for m in reversed(motivos.listar(True))}
        motivos.salvar([motivos.MotivoReq(id=atuais.get(nome.lower()), nome=nome, ativo=True) for nome in s.motivos_perda])
    aplicar(e, s)
    anotar("CONFIGURACAO", f"Aplicou o modelo {s.nome}" + (" (com funil)" if trocar_funil else ""))
    return dto(e)


def minha() -> dict:
    return dto(_da_empresa_logada())


def atualizar(nome: str | None, documento: str | None, marca: str | None = None, trocar_marca: bool = False) -> dict:
    e = _da_empresa_logada()
    if trocar_marca:
        e.marca = (marca or "").strip() or None
    if nome is not None and nome.strip():
        e.nome = nome.strip()
    if documento is not None:
        e.documento = re.sub(r"\D", "", documento) or None
    return dto(e)


def descontos() -> dict:
    """Limites de desconto na proposta sem aprovação (%). None = sem limite."""
    e = _da_empresa_logada()
    return {"vendedor": e.desconto_max_vendedor, "gestor": e.desconto_max_gestor}


def _pct(v: Decimal | None) -> str:
    return "null" if v is None else str(v)


def salvar_descontos(vendedor: Decimal | None, gestor: Decimal | None) -> dict:
    for v in (vendedor, gestor):
        if v is not None and (v < 0 or v > 100):
            raise invalido("Desconto máximo vai de 0 a 100%.")
    e = _da_empresa_logada()
    e.desconto_max_vendedor = vendedor
    e.desconto_max_gestor = gestor
    anotar("CONFIGURACAO", f"Limites de desconto: vendedor {_pct(vendedor)}%, gestor {_pct(gestor)}%")
    return descontos()


def limite_desconto(papel: Papel | str) -> Decimal | None:
    """Até quantos % o papel dá de desconto sem aprovação. None = sem limite (admin nunca tem)."""
    e = _da_empresa_logada()
    if papel == Papel.ADMIN:
        return None
    return e.desconto_max_gestor if papel == Papel.GESTOR else e.desconto_max_vendedor
