"""Contatos: as pessoas com quem a equipe fala. São base comum da empresa (todos veem).

Mexer segue o cliente (organizacao/permissao.py): contato de um cliente é alterado por quem cuida do
cliente (o responsável, a gestão dele, ou qualquer um se o cliente não tem responsável). Contato sem
empresa segue a mesma regra pelo responsável do próprio contato."""
from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.orm import aliased, joinedload

from vantia.modelos import Atividade, CampoPersonalizadoEntidade, Contato, Oportunidade, Organizacao, Relacionamento
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum import referencias as refs
from vantia.modulos.comum.extras import extras_ler
from vantia.modulos.organizacao import permissao, vinculos
from vantia.nucleo.acesso import exigir_gestao, ve_tudo
from vantia.nucleo.comum import Req, buscar, email_valido, exigir, like, max_tam, paginar, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito
from vantia.nucleo.eventos import publicar


class ContatoReq(Req):
    nome: str | None = None
    email: str | None = None
    telefone: str | None = None
    cargo: str | None = None
    observacoes: str | None = None
    organizacao_id: int | None = None
    responsavel_id: int | None = None
    celular: str | None = None
    ramal: str | None = None
    departamento: str | None = None
    papel_legal: bool | None = None
    papel_cobranca: bool | None = None
    papel_autorizacao: bool | None = None
    papel_instalacao: bool | None = None
    extras: dict | None = None


def validar(r: ContatoReq) -> None:
    """As conferências de formato que a tela espera (o @Valid do Java)."""
    exigir(r.nome, "Informe o nome do contato.")
    max_tam(r.nome, 120, "Nome muito longo.")
    email_valido(r.email)
    max_tam(r.email, 160, "E-mail muito longo.")
    max_tam(r.telefone, 30, "Telefone muito longo.")
    max_tam(r.cargo, 80, "Cargo muito longo.")
    max_tam(r.observacoes, 2000, "Observações muito longas.")
    max_tam(r.celular, 30, "Celular muito longo.")
    max_tam(r.ramal, 10, "Ramal muito longo.")
    max_tam(r.departamento, 80, "Departamento muito longo.")


def dto(c: Contato) -> dict:
    papeis = [nome for tem, nome in ((c.papel_legal, "Legal"), (c.papel_cobranca, "Cobrança"),
                                     (c.papel_autorizacao, "Autorização"), (c.papel_instalacao, "Instalação")) if tem]
    return {"id": c.id, "nome": c.nome, "email": c.email, "telefone": c.telefone, "celular": c.celular, "ramal": c.ramal,
            "cargo": c.cargo, "departamento": c.departamento, "papeis": papeis, "papelLegal": c.papel_legal,
            "papelCobranca": c.papel_cobranca, "papelAutorizacao": c.papel_autorizacao,
            "papelInstalacao": c.papel_instalacao, "observacoes": c.observacoes, "organizacao": ref(c.organizacao),
            "responsavel": ref(c.responsavel), "criadoEm": c.criado_em, "atualizadoEm": c.atualizado_em,
            "extras": extras_ler(c.extras)}


def _evento(tipo: str, c: Contato) -> None:
    # Contato é base comum da empresa: o tempo real entrega contato.* a todos (tempo_real.BASE_COMUM),
    # por isso o evento só leva o que qualquer pessoa da empresa já vê na lista de contatos.
    publicar(tipo, {"id": c.id, "nome": c.nome, "email": c.email, "telefone": c.telefone, "celular": c.celular,
                    "organizacaoId": c.organizacao_id, "responsavelId": c.responsavel_id},
             responsavel_id=c.responsavel_id)


_SEM_ACESSO = "Só o responsável pelo cliente ou o gestor dele altera os contatos deste cliente."


def pode_editar(c: Contato) -> bool:
    """Contato de um cliente segue o cliente; contato avulso segue o responsável do contato."""
    if c.organizacao is not None:
        return permissao.pode_editar(c.organizacao)
    return permissao.pode_por_responsavel(c.responsavel_id)


def _exigir_editar(c: Contato) -> None:
    if not pode_editar(c):
        raise NegocioException(403, _SEM_ACESSO)


def _buscar(id_: int | None) -> Contato:
    return buscar(Contato, id_, "Contato")


# ---------------------------------------------------------------- consultas usadas também por outros módulos


def por_final_de_telefone(final8: str) -> list[Contato]:
    """Pré-filtro por telefone, já com os % (quem chama confere o número exato)."""
    return list(db().execute(select(Contato).where(Contato.busca_telefones.like(final8))).scalars())


def por_email(email: str) -> list[Contato]:
    """Contatos com este e-mail (que deve vir em minúsculas)."""
    return list(db().execute(select(Contato).where(func.lower(Contato.email) == email)).scalars())


def da_organizacao(organizacao_id: int) -> list[Contato]:
    return list(db().execute(select(Contato).where(Contato.organizacao_id == organizacao_id)
                             .order_by(func.lower(Contato.nome))).scalars())


def contar_da_organizacao(organizacao_id: int) -> int:
    return db().execute(select(func.count()).select_from(Contato).where(Contato.organizacao_id == organizacao_id)).scalar_one()


# ---------------------------------------------------------------- telas


def pesquisar(q: str | None, pagina: int | None) -> dict:
    digitos = re.sub(r"\D", "", q or "")
    # Com 3+ dígitos também procura pelo telefone/celular (com ou sem máscara).
    por_telefone = f"%{digitos}%" if len(digitos) >= 3 else "#nunca#"
    termo = like(q)
    org = aliased(Organizacao)
    consulta = (select(Contato).outerjoin(org, Contato.organizacao_id == org.id)
                .options(joinedload(Contato.organizacao), joinedload(Contato.responsavel))
                .where(or_(func.lower(Contato.nome).like(termo),
                           func.lower(func.coalesce(Contato.email, "")).like(termo),
                           func.coalesce(Contato.telefone, "").like(termo),
                           func.lower(func.coalesce(org.nome, "")).like(termo),
                           func.lower(func.coalesce(Contato.cargo, "")).like(termo),
                           func.lower(func.coalesce(Contato.departamento, "")).like(termo),
                           func.coalesce(Contato.busca_telefones, "").like(por_telefone)))
                .order_by(func.lower(Contato.nome)))
    return paginar(consulta, pagina, dto)


def detalhe(id_: int) -> dict:
    c = _buscar(id_)
    return {"contato": dto(c), "podeEditar": pode_editar(c), "podeExcluir": ve_tudo() and pode_editar(c),
            "oportunidades": vinculos.oportunidades(Oportunidade.contato_id == id_),
            "atividades": vinculos.atividades(Atividade.contato_id == id_)}


def criar(r: ContatoReq) -> dict:
    c = Contato(nome=r.nome.strip())
    _preencher(c, r)
    _exigir_editar(c)  # não se cadastra contato no cliente de outra pessoa
    c.responsavel = refs.responsavel(r.responsavel_id)
    db().add(c)
    db().flush()
    _evento("contato.criado", c)
    return dto(c)


def atualizar(id_: int, r: ContatoReq) -> dict:
    c = _buscar(id_)
    _exigir_editar(c)
    c.nome = r.nome.strip()
    _preencher(c, r)
    _exigir_editar(c)  # se trocou de empresa, também precisa poder mexer na empresa de destino
    if ve_tudo() and r.responsavel_id is not None:
        c.responsavel = refs.responsavel(r.responsavel_id)
    db().flush()
    _evento("contato.atualizado", c)
    return dto(c)


def excluir(id_: int) -> None:
    exigir_gestao()
    c = _buscar(id_)
    _exigir_editar(c)  # gestor com time só exclui contato de cliente do próprio time
    anotar("EXCLUSAO", f"Contato #{c.id} {c.nome}")
    ligados = sum(db().execute(select(func.count()).select_from(m).where(m.contato_id == id_)).scalar_one()
                  for m in (Oportunidade, Atividade, Relacionamento))
    if ligados > 0:
        raise conflito("Este contato tem oportunidades, atividades ou relacionamento registrado. "
                       "Remova os vínculos antes de excluir.")
    dados = {"id": c.id, "nome": c.nome}
    db().delete(c)
    db().flush()
    publicar("contato.excluido", dados)


def _preencher(c: Contato, r: ContatoReq) -> None:
    """Só mexe no que VEIO na requisição: campo ausente fica como está (antes, mandar só o nome
    apagava telefone, e-mail e tirava o contato da empresa). Mandar vazio ou nulo continua limpando."""
    veio = r.informado
    for campo in ("email", "telefone", "cargo", "observacoes", "celular", "ramal", "departamento"):
        if veio(campo):
            setattr(c, campo, texto(getattr(r, campo)))
    if veio("organizacao_id"):
        c.organizacao = refs.organizacao(r.organizacao_id)
    for campo in ("papel_legal", "papel_cobranca", "papel_autorizacao", "papel_instalacao"):
        if veio(campo) or getattr(c, campo) is None:
            setattr(c, campo, getattr(r, campo) is True)
    c.extras = campos.aplicar(CampoPersonalizadoEntidade.CONTATO, c.extras, r.extras)
