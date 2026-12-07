"""Lista de motivos de perda da empresa. A gestão edita a lista inteira de uma vez (como as etapas).
Motivo removido que já foi usado vira inativo, para o relatório continuar mostrando o nome.
"""
from __future__ import annotations

from sqlalchemy import select

from vantia.modelos import MotivoPerda
from vantia.nucleo.acesso import exigir_gestao
from vantia.nucleo.comum import Req
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido

MAXIMO = 40
PADRAO = ("Preço", "Escolheu concorrente", "Sem orçamento", "Sem resposta", "Não era o momento", "Produto não atende")


class MotivoReq(Req):
    """id None = novo. A ordem da lista é a ordem de exibição."""

    id: int | None = None
    nome: str | None = None
    ativo: bool | None = None


def dto(m: MotivoPerda) -> dict:
    return {"id": m.id, "nome": m.nome, "ativo": m.ativo}


def _todos() -> list[MotivoPerda]:
    return list(db().execute(select(MotivoPerda).order_by(MotivoPerda.ordem, MotivoPerda.id)).scalars())


def _ativos() -> list[MotivoPerda]:
    return [m for m in _todos() if m.ativo]


def listar(inativos: bool = False) -> list[dict]:
    return [dto(m) for m in (_todos() if inativos else _ativos())]


def nomes_ativos() -> list[str]:
    """Nomes dos motivos ativos (para validar o "Perdeu")."""
    return [m.nome for m in _ativos()]


def criar_padrao(empresa_id: int, nomes=None) -> None:
    """Lista inicial de uma conta nova (a do modelo escolhido no cadastro, ou a padrão).
    Roda no cadastro, como SISTEMA: por isso a empresa é informada."""
    for ordem, nome in enumerate(PADRAO if nomes is None else nomes, start=1):
        db().add(MotivoPerda(nome=nome, ordem=ordem, empresa_id=empresa_id))
    db().flush()


def salvar(lista: list[MotivoReq | None] | None) -> list[dict]:
    exigir_gestao()
    lista = lista or []
    if len(lista) > MAXIMO:
        raise invalido(f"No máximo {MAXIMO} motivos.")
    nomes: set[str] = set()
    for r in lista:
        if r is None or r.nome is None or not r.nome.strip():
            raise invalido("Todo motivo precisa de nome.")
        if len(r.nome.strip()) > 80:
            raise invalido("Nome de motivo muito longo (máximo 80).")
        if r.nome.strip().lower() in nomes:
            raise invalido(f'O motivo "{r.nome.strip()}" está repetido.')
        nomes.add(r.nome.strip().lower())
    atuais = {m.id: m for m in _todos()}
    recebidos: set[int] = set()
    for ordem, r in enumerate(lista, start=1):
        if r.id is not None:
            m = atuais.get(r.id)
            if m is None:
                raise invalido("Motivo não encontrado. Recarregue a tela.")
            recebidos.add(r.id)
        else:
            m = MotivoPerda()
            db().add(m)
        m.nome = r.nome.strip()
        m.ordem = ordem
        m.ativo = r.ativo is None or r.ativo
    # Os que sumiram da lista são desativados (o histórico guarda o nome, não o id).
    for m in atuais.values():
        if m.id not in recebidos:
            m.ativo = False
    db().flush()
    return listar(True)
