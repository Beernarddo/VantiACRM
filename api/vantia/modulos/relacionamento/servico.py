""" "Registrar contato" com o cliente (como no Nexo). O histórico é da empresa toda (todos veem);
corrigir ou apagar é de quem registrou (ou de um gestor). Mantém o "último contato" do cliente.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import func, select

from vantia.modelos import Organizacao, Relacionamento
from vantia.modulos.comum import referencias as refs
from vantia.modulos.relacionamento import opcoes
from vantia.modulos.relacionamento.busca import buscar  # noqa: F401  (BuscaService.buscar, reexportado)
from vantia.nucleo import comum
from vantia.nucleo.acesso import eu, ve_tudo
from vantia.nucleo.comum import Req, agora, hoje, max_tam, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar


class RelacionamentoReq(Req):
    data: dt.date | None = None
    tipo: str | None = None
    motivo: str | None = None
    descricao: str | None = None
    contato_id: int | None = None


def validar(r: RelacionamentoReq) -> None:
    max_tam(r.descricao, 2000, "Descrição muito longa.")


def registrar(organizacao_id: int | None, r: RelacionamentoReq) -> int:
    org = refs.organizacao(organizacao_id)
    if org is None:
        raise invalido("Cliente não informado.")
    rel = Relacionamento(organizacao=org, usuario=refs.eu_usuario())
    _preencher(rel, r, org)
    db().add(rel)
    _recalcular_ultimo_contato(org)
    # O histórico é da empresa toda: o evento vai para todos (sem responsavel_id).
    publicar("relacionamento.contato_registrado",
             {"id": rel.id, "organizacaoId": org.id, "organizacao": org.nome, "contatoId": rel.contato_id,
              "data": rel.data, "tipo": rel.tipo, "motivo": rel.motivo, "usuarioId": rel.usuario_id})
    return rel.id


def editar(id_: int, r: RelacionamentoReq) -> None:
    rel = _buscar_meu(id_)
    _preencher(rel, r, rel.organizacao)
    rel.editado_em = agora()
    _recalcular_ultimo_contato(rel.organizacao)


def excluir(id_: int) -> None:
    rel = _buscar_meu(id_)
    org = rel.organizacao
    db().delete(rel)
    _recalcular_ultimo_contato(org)


def _preencher(rel: Relacionamento, r: RelacionamentoReq, org: Organizacao) -> None:
    if r.tipo is None or r.tipo not in opcoes.TIPOS:
        raise invalido("Escolha o tipo de contato.")
    motivo = texto(r.motivo)
    if motivo is not None and motivo not in opcoes.MOTIVOS:
        raise invalido("Motivo inválido.")
    data = hoje() if r.data is None else r.data
    if data > hoje():
        raise invalido("A data do contato não pode ser no futuro. Para agendar, use a Agenda.")
    descricao = texto(r.descricao)
    if descricao is None:
        raise invalido("Conte como foi o contato.")
    contato = refs.contato(r.contato_id)
    if contato is not None and contato.organizacao_id != org.id:
        raise invalido("Este contato não é deste cliente.")
    rel.data = data
    rel.tipo = r.tipo
    rel.motivo = motivo
    rel.descricao = descricao
    rel.contato = contato


def _buscar_meu(id_: int) -> Relacionamento:
    rel = comum.buscar(Relacionamento, id_, "Registro")
    if not ve_tudo() and rel.usuario_id != eu().id:
        raise NegocioException(403, "Só quem registrou (ou um gestor) pode corrigir ou apagar.")
    return rel


def _recalcular_ultimo_contato(org: Organizacao) -> None:
    db().flush()
    org.ultimo_contato = db().execute(select(func.max(Relacionamento.data))
                                      .where(Relacionamento.organizacao_id == org.id)).scalar()
