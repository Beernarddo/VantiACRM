"""Nota do lead (0 a 100) por regras da empresa, sem IA: cada regra que bate soma ou tira pontos
(ex.: origem contém "Indicação" +30, tem e-mail +10, interesse contém "estudante" -20).
Sem regras cadastradas, os leads ficam sem nota.
"""
from __future__ import annotations

from sqlalchemy import select

from vantia.modelos import CampoPersonalizadoEntidade, Lead, RegraPontuacao, RegraPontuacaoOperador
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum.extras import extras_ler
from vantia.nucleo.acesso import exigir_gestao
from vantia.nucleo.comum import Req
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido

MAXIMO = 40
Operador = RegraPontuacaoOperador

# Campo da regra -> (nome na tela, atributo do lead).
_FIXOS: dict[str, tuple[str, str]] = {
    "ORIGEM": ("Origem", "origem"),
    "CAMPANHA": ("Campanha", "campanha"),
    "INTERESSE": ("Interesse", "interesse"),
    "CONTATO": ("Nome do contato", "contato_nome"),
    "TELEFONE": ("Telefone", "telefone"),
    "EMAIL": ("E-mail", "email"),
    "CNPJ": ("CNPJ", "cnpj"),
}


class RegraReq(Req):
    campo: str | None = None
    operador: str | None = None
    valor: str | None = None
    pontos: int | None = None


def _operador(valor: str | None) -> RegraPontuacaoOperador | None:
    """Operador desconhecido é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return Operador[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def campos_disponiveis() -> list[dict]:
    fixos = [{"chave": k, "nome": nome} for k, (nome, _) in _FIXOS.items()]
    return fixos + [{"chave": f"c{c['id']}", "nome": c["nome"]} for c in campos.listar(CampoPersonalizadoEntidade.LEAD)]


def regras() -> list[RegraPontuacao]:
    """Regras da empresa, para calcular várias notas de uma vez."""
    return list(db().execute(select(RegraPontuacao).order_by(RegraPontuacao.ordem, RegraPontuacao.id)).scalars())


def listar() -> list[dict]:
    return [{"id": r.id, "campo": r.campo, "operador": r.operador, "valor": r.valor, "pontos": r.pontos} for r in regras()]


def salvar(lista: list[RegraReq | None] | None) -> list[dict]:
    """Substitui as regras pela lista recebida."""
    lista = lista or []
    operadores = [None if r is None else _operador(r.operador) for r in lista]  # corpo malformado vem antes de tudo
    exigir_gestao()
    if len(lista) > MAXIMO:
        raise invalido(f"No máximo {MAXIMO} regras.")
    validos = {c["chave"] for c in campos_disponiveis()}
    novas: list[RegraPontuacao] = []
    for ordem, (r, operador) in enumerate(zip(lista, operadores), start=1):
        if r is None or r.campo is None or r.campo not in validos:
            raise invalido("Escolha o campo de cada regra.")
        if operador is None:
            raise invalido("Escolha a condição de cada regra.")
        if r.pontos is None or r.pontos < -100 or r.pontos > 100 or r.pontos == 0:
            raise invalido("Pontos de -100 a 100 (diferente de zero).")
        valor = None if r.valor is None or not r.valor.strip() else r.valor.strip()
        if operador != Operador.PREENCHIDO and valor is None:
            raise invalido("Informe o valor da condição.")
        if valor is not None and len(valor) > 120:
            raise invalido("Valor muito longo.")
        novas.append(RegraPontuacao(ordem=ordem, campo=r.campo, operador=operador,
                                    valor=None if operador == Operador.PREENCHIDO else valor, pontos=r.pontos))
    for antiga in regras():
        db().delete(antiga)
    db().flush()
    db().add_all(novas)
    db().flush()
    return listar()


def nota(l: Lead, regras_: list[RegraPontuacao]) -> int | None:
    """Nota de 0 a 100; None quando a empresa não tem regras."""
    if not regras_:
        return None
    extras = None
    soma = 0
    for r in regras_:
        if r.campo.startswith("c"):  # c{id}: campo personalizado (os fixos são em maiúsculas)
            if extras is None:
                extras = extras_ler(l.extras)
            v = _como_texto(extras.get(r.campo[1:]))
        else:
            fixo = _FIXOS.get(r.campo)
            v = None if fixo is None else getattr(l, fixo[1])
        if _atende(r, v):
            soma += r.pontos
    return max(0, min(100, soma))


def _como_texto(x) -> str | None:
    if x is None:
        return None
    if isinstance(x, bool):
        return "true" if x else "false"
    return str(x)


def _atende(r: RegraPontuacao, v: str | None) -> bool:
    cheio = v is not None and bool(v.strip()) and v != "false"
    if r.operador == Operador.PREENCHIDO:
        return cheio
    if r.operador == Operador.IGUAL:
        return cheio and v.strip().lower() == r.valor.lower()
    return cheio and r.valor.lower() in v.lower()
