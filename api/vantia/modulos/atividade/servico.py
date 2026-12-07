"""Atividades: tarefas, reuniões, ligações, e-mails, WhatsApp e notas (Agenda e linha do tempo).

Vendedor vê só as dele; gestor/admin escolhem um responsável ou veem todas as visíveis.
As funções de consulta do fim do arquivo são o que era o AtividadeRepository do Java.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from vantia.modelos import Atividade, AtividadeResultadoLigacao, AtividadeTipo
from vantia.modulos.comum import referencias as refs
from vantia.modulos.oportunidade import servico as oportunidades
from vantia.nucleo.acesso import Escopo, eu, exigir_ver, ve_tudo
from vantia.nucleo.comum import Req, agora, exigir, hoje, max_tam, paginar, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar

Tipo = AtividadeTipo
Resultado = AtividadeResultadoLigacao

INICIO = dt.datetime(1970, 1, 1)
FIM = dt.datetime(9999, 1, 1)

TITULO_PADRAO = {Tipo.TAREFA: "Tarefa", Tipo.REUNIAO: "Reunião", Tipo.LIGACAO: "Ligação",
                 Tipo.EMAIL: "E-mail", Tipo.WHATSAPP: "WhatsApp", Tipo.NOTA: "Nota"}

RESULTADO = {Resultado.ATENDEU: "atendeu", Resultado.NAO_ATENDEU: "não atendeu", Resultado.CAIXA_POSTAL: "caixa postal",
             Resultado.NUMERO_ERRADO: "número errado", Resultado.RETORNAR: "pediu retorno"}

# O que a resposta (dto) lê de cada atividade: carregado junto, numa consulta só.
JUNTA = (joinedload(Atividade.responsavel), joinedload(Atividade.oportunidade),
         joinedload(Atividade.contato), joinedload(Atividade.organizacao))


class AtividadeReq(Req):
    """tipo e resultadoLigacao chegam como texto (nome do enum); o serviço também aceita o enum."""

    tipo: str | None = None
    titulo: str | None = None
    descricao: str | None = None
    prazo: dt.datetime | None = None
    concluida: bool | None = None
    resultado_ligacao: str | None = None
    duracao_min: int | None = None
    responsavel_id: int | None = None
    oportunidade_id: int | None = None
    contato_id: int | None = None
    organizacao_id: int | None = None


def _enum(classe, valor):
    """Nome de enum desconhecido é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return classe[str(valor)]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def validar(r: AtividadeReq) -> None:
    """A validação do corpo que o controller Java fazia (@Valid)."""
    _enum(Resultado, r.resultado_ligacao)
    # Prazo é data e hora local, sem fuso (como a coluna).
    if r.prazo is not None and r.prazo.tzinfo is not None:
        raise invalido("Dados inválidos.")
    exigir(_enum(Tipo, r.tipo), "Escolha o tipo da atividade.")
    max_tam(r.titulo, 160, "Título muito longo.")
    max_tam(r.descricao, 4000, "Descrição muito longa.")
    if r.duracao_min is not None and not 0 <= r.duracao_min <= 1440:
        raise invalido("Duração inválida.")


def dto(a: Atividade) -> dict:
    atrasada = not a.concluida and a.prazo is not None and a.prazo < agora()
    op = None if a.oportunidade is None else {"id": a.oportunidade.id, "nome": a.oportunidade.titulo}
    return {"id": a.id, "tipo": a.tipo, "titulo": a.titulo, "descricao": a.descricao, "prazo": a.prazo,
            "concluida": a.concluida, "concluidaEm": a.concluida_em, "atrasada": atrasada,
            "resultadoLigacao": a.resultado_ligacao, "duracaoMin": a.duracao_min,
            "responsavel": ref(a.responsavel), "oportunidade": op, "contato": ref(a.contato),
            "organizacao": ref(a.organizacao), "criadoEm": a.criado_em}


def _evento(tipo: str, a: Atividade) -> None:
    publicar(tipo, {"id": a.id, "tipo": a.tipo, "titulo": a.titulo, "prazo": a.prazo, "concluida": a.concluida,
                    "responsavelId": a.responsavel.id,
                    "oportunidadeId": None if a.oportunidade is None else a.oportunidade.id,
                    "contatoId": None if a.contato is None else a.contato.id,
                    "organizacaoId": None if a.organizacao is None else a.organizacao.id},
             responsavel_id=a.responsavel.id)


# ---------------------------------------------------------------- telas


def listar(filtro: str | None, responsavel_id: int | None, pagina: int | None) -> dict:
    """filtro: atrasadas, hoje (padrão), proximas, sem-prazo, concluidas."""
    resp = Escopo.com_filtro(responsavel_id)
    momento = agora()
    amanha = dt.datetime.combine(hoje() + dt.timedelta(days=1), dt.time.min)
    do_escopo = resp.filtrar(Atividade.responsavel_id)
    base = select(Atividade).options(*JUNTA)
    if filtro == "atrasadas":
        consulta = _pendentes_entre(INICIO, momento, resp)
    elif filtro == "proximas":
        consulta = _pendentes_entre(amanha, FIM, resp)
    elif filtro == "sem-prazo":
        consulta = base.where(Atividade.concluida.is_(False), Atividade.prazo.is_(None), do_escopo).order_by(Atividade.criado_em.desc())
    elif filtro == "concluidas":
        consulta = base.where(Atividade.concluida.is_(True), do_escopo).order_by(Atividade.concluida_em.desc())
    else:
        consulta = _pendentes_entre(momento, amanha, resp)
    return paginar(consulta, pagina, dto)


def calendario(de: dt.date | None, ate: dt.date | None, responsavel_id: int | None) -> list[dict]:
    """Calendário da Agenda: datas inclusivas, no máximo ~6 semanas por vez."""
    if de is None or ate is None or ate < de:
        raise invalido("Período inválido.")
    if de + dt.timedelta(days=62) < ate:
        raise invalido("Período máximo: 2 meses.")
    resp = Escopo.com_filtro(responsavel_id)
    ini = dt.datetime.combine(de, dt.time.min)
    fim = dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)
    # O que tem prazo no intervalo, mais o que foi registrado sem prazo (nota, ligação feita) e concluído no intervalo.
    lista = db().execute(select(Atividade).options(*JUNTA).where(
        resp.filtrar(Atividade.responsavel_id),
        or_((Atividade.prazo >= ini) & (Atividade.prazo < fim),
            Atividade.prazo.is_(None) & Atividade.concluida.is_(True) & (Atividade.concluida_em >= ini) & (Atividade.concluida_em < fim)))
        .order_by(Atividade.prazo, Atividade.concluida_em)).scalars()
    return [dto(a) for a in lista]


def criar(r: AtividadeReq) -> dict:
    tipo = _enum(Tipo, r.tipo)
    a = Atividade(tipo=tipo, titulo="", responsavel=refs.responsavel(r.responsavel_id), criado_por=refs.eu_usuario())
    _preencher(a, r)
    # Nota e ligação com resultado são registro do que já aconteceu: nascem concluídas.
    registro = tipo == Tipo.NOTA or (tipo == Tipo.LIGACAO and r.resultado_ligacao is not None)
    a.concluir(registro or r.concluida is True)
    db().add(a)
    db().flush()
    _evento("atividade.criada", a)
    return dto(a)


def atualizar(id_: int, r: AtividadeReq) -> dict:
    a = _buscar(id_)
    estava = a.concluida
    a.tipo = _enum(Tipo, r.tipo)
    if ve_tudo() and r.responsavel_id is not None:
        a.responsavel = refs.responsavel(r.responsavel_id)
    _preencher(a, r)
    if r.concluida is not None and r.concluida != a.concluida:
        a.concluir(r.concluida)
    if a.concluida and not estava:
        _evento("atividade.concluida", a)
    return dto(a)


def concluir(id_: int, concluida: bool) -> dict:
    a = _buscar(id_)
    if a.concluida != concluida:
        a.concluir(concluida)
        if concluida:
            _evento("atividade.concluida", a)
    return dto(a)


def excluir(id_: int) -> None:
    a = _buscar(id_)
    if not ve_tudo() and a.criado_por_id != eu().id:
        raise NegocioException(403, "Só quem criou a atividade (ou um gestor) pode excluí-la.")
    dados = {"id": a.id, "tipo": a.tipo, "titulo": a.titulo, "responsavelId": a.responsavel_id, "oportunidadeId": a.oportunidade_id}
    db().delete(a)
    db().flush()
    publicar("atividade.excluida", dados, responsavel_id=dados["responsavelId"])


def _preencher(a: Atividade, r: AtividadeReq) -> None:
    tipo = _enum(Tipo, r.tipo)
    resultado = _enum(Resultado, r.resultado_ligacao)
    titulo = texto(r.titulo)
    if titulo is None:
        titulo = TITULO_PADRAO[tipo]
        if resultado is not None:
            titulo += f" ({RESULTADO[resultado]})"
    a.titulo = titulo
    a.descricao = texto(r.descricao)
    a.prazo = r.prazo
    a.resultado_ligacao = resultado if tipo == Tipo.LIGACAO else None
    a.duracao_min = r.duracao_min

    # Vínculos: a oportunidade (se houver) precisa ser visível para quem está registrando.
    op = None if r.oportunidade_id is None else oportunidades.buscar(r.oportunidade_id)
    contato = refs.contato(r.contato_id)
    org = refs.organizacao(r.organizacao_id)
    if op is not None:
        if contato is None:
            contato = op.contato
        if org is None:
            org = op.organizacao
    if org is None and contato is not None:
        org = contato.organizacao
    a.oportunidade = op
    a.contato = contato
    a.organizacao = org


def _buscar(id_: int | None) -> Atividade:
    a = None if id_ is None else db().get(Atividade, id_)
    if a is None:
        raise NegocioException.nao_encontrado("Atividade")
    exigir_ver(a.responsavel_id, "Atividade")
    return a


# ---------------------------------------------------------------- consultas (painel, visão geral, oportunidade)


def _pendentes_entre(de: dt.datetime, ate: dt.datetime, escopo: Escopo):
    return (select(Atividade).options(*JUNTA)
            .where(Atividade.concluida.is_(False), Atividade.prazo >= de, Atividade.prazo < ate,
                   escopo.filtrar(Atividade.responsavel_id)).order_by(Atividade.prazo))


def pendentes_entre(de: dt.datetime, ate: dt.datetime, escopo: Escopo, limite: int) -> list[Atividade]:
    """As primeiras `limite` pendentes com prazo entre de e ate, pela ordem do prazo."""
    return list(db().execute(_pendentes_entre(de, ate, escopo).limit(limite)).scalars())


def contar_pendentes_entre(de: dt.datetime, ate: dt.datetime, escopo: Escopo) -> int:
    return db().execute(select(func.count()).select_from(Atividade).where(
        Atividade.concluida.is_(False), Atividade.prazo >= de, Atividade.prazo < ate,
        escopo.filtrar(Atividade.responsavel_id))).scalar_one()


def contar_atrasadas(momento: dt.datetime, escopo: Escopo) -> int:
    return db().execute(select(func.count()).select_from(Atividade).where(
        Atividade.concluida.is_(False), Atividade.prazo < momento, escopo.filtrar(Atividade.responsavel_id))).scalar_one()


def da_oportunidade(oportunidade_id: int, escopo: Escopo) -> list[Atividade]:
    return list(db().execute(select(Atividade).options(*JUNTA)
                             .where(Atividade.oportunidade_id == oportunidade_id, escopo.filtrar(Atividade.responsavel_id))
                             .order_by(Atividade.concluida, Atividade.prazo, Atividade.criado_em.desc())).scalars())


def concluidas_no_periodo(de: dt.datetime, ate: dt.datetime, escopo: Escopo) -> list[Atividade]:
    return list(db().execute(select(Atividade).options(joinedload(Atividade.responsavel)).where(
        Atividade.concluida.is_(True), Atividade.concluida_em >= de, Atividade.concluida_em < ate,
        escopo.filtrar(Atividade.responsavel_id))).scalars())
