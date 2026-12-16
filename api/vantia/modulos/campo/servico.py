"""Campos personalizados por empresa. Os valores de um registro ficam num JSON {"<id do campo>": valor}.
Valida tipo, opção de lista e obrigatório; campo desativado some das telas mas o valor fica guardado.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select

from vantia.modelos import CampoPersonalizado, CampoPersonalizadoEntidade, CampoPersonalizadoTipo
from vantia.modulos.comum.extras import extras_ler
from vantia.nucleo.comum import Req, buscar, exigir, max_tam
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import _padrao

MAX_POR_ENTIDADE = 30

Entidade = CampoPersonalizadoEntidade
Tipo = CampoPersonalizadoTipo


class CampoReq(Req):
    entidade: str | None = None
    nome: str | None = None
    tipo: str | None = None
    opcoes: str | None = None
    obrigatorio: bool | None = None
    ordem: int | None = None


def _enum(tipo, valor: str | None):
    """Enum vindo como texto: desconhecido é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return tipo[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def entidade_de(valor: str | None) -> CampoPersonalizadoEntidade | None:
    return _enum(Entidade, valor)


def _validar(r: CampoReq) -> tuple[CampoPersonalizadoEntidade, CampoPersonalizadoTipo]:
    entidade, tipo = _enum(Entidade, r.entidade), _enum(Tipo, r.tipo)
    exigir(entidade, "Escolha onde o campo aparece.")
    exigir(r.nome, "Dê um nome para o campo.")
    max_tam(r.nome, 60, "Nome muito longo.")
    exigir(tipo, "Escolha o tipo do campo.")
    max_tam(r.opcoes, 2000, "Opções demais.")
    return entidade, tipo


def opcoes_de(c: CampoPersonalizado) -> list[str]:
    if c.opcoes is None or not c.opcoes.strip():
        return []
    return [s.strip() for s in c.opcoes.split("\n") if s.strip()]


def dto(c: CampoPersonalizado) -> dict:
    return {"id": c.id, "entidade": c.entidade, "nome": c.nome, "tipo": c.tipo, "opcoes": opcoes_de(c),
            "obrigatorio": c.obrigatorio, "ordem": c.ordem}


def _ativos(entidade: CampoPersonalizadoEntidade) -> list[CampoPersonalizado]:
    return list(db().execute(select(CampoPersonalizado).where(
        CampoPersonalizado.entidade == entidade, CampoPersonalizado.ativo.is_(True))
        .order_by(CampoPersonalizado.ordem, CampoPersonalizado.id)).scalars())


def listar(entidade: CampoPersonalizadoEntidade | None = None) -> list[dict]:
    """Campos ativos de um cadastro (sem `entidade`, de todos)."""
    if entidade is not None:
        return [dto(c) for c in _ativos(entidade)]
    todos = db().execute(select(CampoPersonalizado).where(CampoPersonalizado.ativo.is_(True))
                         .order_by(CampoPersonalizado.entidade, CampoPersonalizado.ordem, CampoPersonalizado.id)).scalars()
    return [dto(c) for c in todos]


def criar(r: CampoReq) -> dict:
    entidade, tipo = _validar(r)
    n = db().execute(select(func.count()).select_from(CampoPersonalizado).where(
        CampoPersonalizado.entidade == entidade, CampoPersonalizado.ativo.is_(True))).scalar_one()
    if n >= MAX_POR_ENTIDADE:
        raise invalido(f"Máximo de {MAX_POR_ENTIDADE} campos por cadastro.")
    c = CampoPersonalizado(entidade=entidade, nome=r.nome.strip(), tipo=tipo)
    _preencher(c, r, tipo)
    db().add(c)
    db().flush()
    return dto(c)


def atualizar(id_: int, r: CampoReq) -> dict:
    _, tipo = _validar(r)
    c = buscar(CampoPersonalizado, id_, "Campo")
    if c.tipo != tipo:
        raise invalido("O tipo do campo não muda depois de criado. Crie outro campo.")
    c.nome = r.nome.strip()
    _preencher(c, r, tipo)
    return dto(c)


def remover(id_: int) -> None:
    """Desativa: some das telas, mas os valores já gravados ficam (dá para reativar sem perder)."""
    buscar(CampoPersonalizado, id_, "Campo").ativo = False


def _preencher(c: CampoPersonalizado, r: CampoReq, tipo: CampoPersonalizadoTipo) -> None:
    if tipo == Tipo.LISTA:
        ops = list(dict.fromkeys(s.strip() for s in re.split(r"\r?\n", r.opcoes or "") if s.strip()))
        if not ops:
            raise invalido("Campo de lista precisa de pelo menos uma opção (uma por linha).")
        c.opcoes = "\n".join(ops)
    else:
        c.opcoes = None
    c.obrigatorio = bool(r.obrigatorio)
    if r.ordem is not None:
        c.ordem = r.ordem


def aplicar(entidade: CampoPersonalizadoEntidade, atual_json: str | None, valores: dict | None) -> str | None:
    """Valida e normaliza os valores recebidos e mistura com os atuais. valores None = não mexer.
    Obrigatório só é cobrado quando a tela manda os valores (importações e integrações não)."""
    if valores is None:
        return atual_json
    _conferir_tamanho(valores)
    resultado = dict(ler(atual_json))
    for c in _ativos(entidade):
        normal = _normalizar(c, valores.get(str(c.id)))
        if normal is None:
            if c.obrigatorio:
                raise invalido(f'Preencha o campo "{c.nome}".')
            resultado.pop(str(c.id), None)
        else:
            resultado[str(c.id)] = normal
    try:
        s = json.dumps(resultado, default=_padrao, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raise invalido("Valores inválidos nos campos personalizados.") from None
    if len(s) > 8000:
        raise invalido("Campos personalizados com conteúdo demais.")
    return s if resultado else None


# O que chega em `extras` é {"<id do campo>": valor simples}. Qualquer coisa fora disso é recusada logo na
# entrada, antes de qualquer trabalho: muitas chaves, objeto ou lista aninhados, texto enorme.
MAX_CHAVES_EXTRAS = 100
MAX_TEXTO_EXTRA = 2000


def _conferir_tamanho(valores) -> None:
    if not isinstance(valores, dict) or len(valores) > MAX_CHAVES_EXTRAS:
        raise invalido("Campos personalizados demais.")
    for k, v in valores.items():
        if len(str(k)) > 40 or isinstance(v, (dict, list, tuple)) or (isinstance(v, str) and len(v) > MAX_TEXTO_EXTRA):
            raise invalido("Valores inválidos nos campos personalizados.")


def ler(extras_json: str | None) -> dict:
    return extras_ler(extras_json)


def _como_texto(v) -> str:
    """O texto do valor como o JSON o escreveria (true/false para sim e não)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v).strip()


def _numero(s: str) -> Decimal | None:
    """ "R$ 1.200,50", "1200.50", "1,200.50" -> 1200.50 (mesma regra da importação de planilha)."""
    t = re.sub(r"[^0-9,.-]", "", s)
    if not t:
        return None
    virgula, ponto = t.rfind(","), t.rfind(".")
    if virgula >= 0 and ponto >= 0:
        t = t.replace(".", "").replace(",", ".") if virgula > ponto else t.replace(",", "")
    elif virgula >= 0:
        t = t.replace(".", "").replace(",", ".")
    elif ponto >= 0 and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")  # 1.200 = mil e duzentos
    return Decimal(t)


def _normalizar(c: CampoPersonalizado, v):
    if v is None:
        return None
    s = _como_texto(v)
    if not s:
        return None
    if c.tipo == Tipo.TEXTO:
        return s[:500]
    if c.tipo == Tipo.NUMERO:
        try:
            if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
                return Decimal(str(v))
            return _numero(s)
        except InvalidOperation:
            raise invalido(f'"{c.nome}" precisa ser um número.') from None
    if c.tipo == Tipo.DATA:
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s[:10]):
                raise ValueError
            return dt.date.fromisoformat(s[:10]).isoformat()
        except ValueError:
            raise invalido(f'"{c.nome}" precisa ser uma data.') from None
    if c.tipo == Tipo.LISTA:
        if s not in opcoes_de(c):
            raise invalido(f'Opção inválida em "{c.nome}".')
        return s
    # SIM_NAO
    if isinstance(v, bool):
        return v
    if s.lower() in ("true", "sim", "s", "1"):
        return True
    if s.lower() in ("false", "nao", "não", "n", "0"):
        return False
    raise invalido(f'"{c.nome}" é sim ou não.')
