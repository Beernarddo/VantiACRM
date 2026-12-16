"""Automações: regras que agem sozinhas. As de evento (venda ganha, entrou na etapa, campo
preenchido) agem na hora, dentro da transação de quem fez a ação; as de tempo (parado, fora da
periodicidade) rodam a cada hora para todas as empresas, uma de cada vez e cada uma na sua própria
transação. Cada regra age uma vez por alvo e situação (tabela automacao_execucoes), então não enche
a agenda de tarefas repetidas.
"""
from __future__ import annotations

import datetime as dt
import logging
from contextvars import ContextVar

from sqlalchemy import func, select

from vantia.modelos import (
    Atividade,
    AtividadeTipo,
    Automacao,
    AutomacaoAcao,
    AutomacaoExecucao,
    AutomacaoTipo,
    Empresa,
    Etapa,
    HistoricoOportunidade,
    Lead,
    LeadStatus,
    ModeloMensagem,
    ModeloMensagemCanal,
    Oportunidade,
    OportunidadeStatus,
    Organizacao,
    OrganizacaoSituacao,
    Usuario,
)
from vantia.modulos.funil import servico as funil
from vantia.nucleo.acesso import eu_ou_none, exigir_gestao
from vantia.nucleo.comum import Req, agora, buscar, hoje
from vantia.nucleo.db import como_empresa, como_sistema, db
from vantia.nucleo.erros import invalido
from vantia.nucleo.eventos import publicar

log = logging.getLogger("vantia.automacao")

LIMITE_POR_REGRA = 200

# Ações permitidas em cada gatilho. As por tempo e de lead/cliente só criam tarefa.
ACOES: dict[AutomacaoTipo, frozenset[AutomacaoAcao]] = {
    AutomacaoTipo.LEAD_PARADO: frozenset({AutomacaoAcao.TAREFA}),
    AutomacaoTipo.OPORTUNIDADE_PARADA: frozenset({AutomacaoAcao.TAREFA}),
    AutomacaoTipo.FORA_PERIODICIDADE: frozenset({AutomacaoAcao.TAREFA}),
    AutomacaoTipo.VENDA_GANHA: frozenset({AutomacaoAcao.TAREFA, AutomacaoAcao.RESPONSAVEL, AutomacaoAcao.MENSAGEM}),
    AutomacaoTipo.ENTROU_ETAPA: frozenset({AutomacaoAcao.TAREFA, AutomacaoAcao.RESPONSAVEL, AutomacaoAcao.MENSAGEM}),
    AutomacaoTipo.CAMPO_PREENCHIDO: frozenset(AutomacaoAcao),
}


class AutomacaoReq(Req):
    tipo: AutomacaoTipo | None = None
    dias: int | None = None
    prazo_dias: int | None = None
    etapa_id: int | None = None
    titulo: str | None = None
    ativo: bool | None = None
    acao: AutomacaoAcao | None = None
    campo: str | None = None
    usuario_id: int | None = None
    etapa_destino_id: int | None = None
    modelo_id: int | None = None


def dto(a: Automacao) -> dict:
    return {"id": a.id, "tipo": a.tipo, "acao": a.acao, "ativo": a.ativo, "dias": a.dias, "prazoDias": a.prazo_dias,
            "etapaId": a.etapa_id, "campo": a.campo, "usuarioId": a.usuario_id, "etapaDestinoId": a.etapa_destino_id,
            "modeloId": a.modelo_id, "titulo": a.titulo}


# ---------------------------------------------------------------- cadastro


def listar() -> list[dict]:
    return [dto(a) for a in db().execute(select(Automacao).order_by(Automacao.tipo, Automacao.id)).scalars()]


def criar(r: AutomacaoReq) -> dict:
    exigir_gestao()
    a = Automacao(tipo=r.tipo)
    _preencher(a, r)
    db().add(a)
    db().flush()
    return dto(a)


def atualizar(id_: int, r: AutomacaoReq) -> dict:
    exigir_gestao()
    a = buscar(Automacao, id_, "Automação")
    if a.tipo != r.tipo:
        raise invalido("O tipo da automação não muda. Crie outra.")
    _preencher(a, r)
    return dto(a)


def excluir(id_: int) -> None:
    exigir_gestao()
    db().delete(buscar(Automacao, id_, "Automação"))


def _preencher(a: Automacao, r: AutomacaoReq) -> None:
    por_tempo = r.tipo in (AutomacaoTipo.LEAD_PARADO, AutomacaoTipo.OPORTUNIDADE_PARADA)
    if por_tempo and r.dias is None:
        raise invalido("Informe depois de quantos dias parado.")
    if r.tipo == AutomacaoTipo.ENTROU_ETAPA and buscar(Etapa, r.etapa_id) is None:
        raise invalido("Escolha a etapa.")
    if r.tipo == AutomacaoTipo.CAMPO_PREENCHIDO and r.campo not in {c["chave"] for c in funil.campos_disponiveis()}:
        raise invalido("Escolha o campo.")
    acao = AutomacaoAcao.TAREFA if r.acao is None else r.acao
    if acao not in ACOES[r.tipo]:
        raise invalido("Esta ação não vale para este gatilho.")
    titulo = "" if r.titulo is None else r.titulo.strip()
    if acao == AutomacaoAcao.TAREFA:
        if not titulo:
            raise invalido("Dê um título para a tarefa.")
    elif acao == AutomacaoAcao.RESPONSAVEL:
        u = buscar(Usuario, r.usuario_id)
        if u is None or not u.ativo:
            raise invalido("Escolha o novo responsável (usuário ativo).")
        titulo = f"Passar para {u.nome}"
    elif acao == AutomacaoAcao.ETAPA:
        e = buscar(Etapa, r.etapa_destino_id)
        if e is None:
            raise invalido("Escolha a etapa de destino.")
        titulo = f"Mover para {e.nome}"
    else:
        m = buscar(ModeloMensagem, r.modelo_id)
        if m is None or not m.ativo:
            raise invalido("Escolha o modelo de mensagem.")
        titulo = ("E-mail: " if m.canal == ModeloMensagemCanal.EMAIL else "WhatsApp: ") + m.nome
    a.acao = acao
    a.dias = r.dias if por_tempo else None
    a.etapa_id = r.etapa_id if r.tipo == AutomacaoTipo.ENTROU_ETAPA else None
    a.campo = r.campo if r.tipo == AutomacaoTipo.CAMPO_PREENCHIDO else None
    a.usuario_id = r.usuario_id if acao == AutomacaoAcao.RESPONSAVEL else None
    a.etapa_destino_id = r.etapa_destino_id if acao == AutomacaoAcao.ETAPA else None
    a.modelo_id = r.modelo_id if acao == AutomacaoAcao.MENSAGEM else None
    a.prazo_dias = 0 if r.prazo_dias is None else r.prazo_dias
    a.titulo = titulo[:160]
    if r.ativo is not None:
        a.ativo = r.ativo


# ---------------------------------------------------------------- eventos
# (rodam dentro da transação de quem fez a ação; o serviço de oportunidades chama estes ganchos)


def ao_ganhar(o: Oportunidade) -> None:
    """Chamado quando a oportunidade é marcada como ganha."""
    for a in _em_ordem(_ativas(AutomacaoTipo.VENDA_GANHA)):
        _executar(a, o, "ganha")


# Automação que move etapa que dispara automação... a corrente para no quarto elo.
_profundidade: ContextVar[int] = ContextVar("vantia_automacao_profundidade", default=0)


def ao_entrar_etapa(o: Oportunidade) -> None:
    """Chamado quando a oportunidade entra numa etapa (criada nela ou movida para ela)."""
    if _profundidade.get() > 3:
        return
    t = _profundidade.set(_profundidade.get() + 1)
    try:
        for a in _em_ordem(_ativas(AutomacaoTipo.ENTROU_ETAPA)):
            if o.etapa_id == a.etapa_id:
                _executar(a, o, "etapa")
    finally:
        _profundidade.reset(t)


def ao_preencher(o: Oportunidade, campos: set[str]) -> None:
    """Chamado quando campos da oportunidade passam de vazios a preenchidos (chaves de
    funil.campos_disponiveis: valor, organizacao, contato, previsaoFechamento, produto, itens, c{id})."""
    if o.status != OportunidadeStatus.ABERTA:
        return
    for a in _em_ordem(_ativas(AutomacaoTipo.CAMPO_PREENCHIDO)):
        if a.campo in campos:
            _executar(a, o, "campo")


def _ativas(tipo: AutomacaoTipo) -> list[Automacao]:
    return list(db().execute(select(Automacao).where(Automacao.ativo.is_(True), Automacao.tipo == tipo)
                             .order_by(Automacao.id)).scalars())


def _em_ordem(lista: list[Automacao]) -> list[Automacao]:
    """Troca de responsável e de etapa primeiro: a tarefa/mensagem criada depois já vai para a pessoa certa."""
    ordem = {AutomacaoAcao.RESPONSAVEL: 0, AutomacaoAcao.ETAPA: 1}
    return sorted(lista, key=lambda a: ordem.get(a.acao, 2))


def _ja_executou(automacao_id: int, alvo_id: int, chave: str) -> bool:
    return db().execute(select(func.count()).select_from(AutomacaoExecucao).where(
        AutomacaoExecucao.automacao_id == automacao_id, AutomacaoExecucao.alvo_id == alvo_id,
        AutomacaoExecucao.chave == chave)).scalar_one() > 0


def _marcar(a: Automacao, alvo_id: int, chave: str) -> None:
    db().add(AutomacaoExecucao(automacao_id=a.id, alvo_id=alvo_id, chave=chave))
    db().flush()


def _evento_oportunidade(tipo: str, o: Oportunidade) -> None:
    """A automação grava direto na oportunidade: o evento para as integrações e a tela sai daqui."""
    publicar(tipo, {"id": o.id, "titulo": o.titulo, "status": o.status, "valor": o.valor, "etapaId": o.etapa_id,
                    "etapa": o.etapa.nome, "responsavelId": o.responsavel_id, "automacao": True},
             responsavel_id=o.responsavel_id)


def _executar(a: Automacao, o: Oportunidade, chave: str) -> None:
    """Executa a ação da regra na oportunidade, uma vez por regra + oportunidade + situação."""
    from vantia.modulos.oportunidade import inspecao

    if _ja_executou(a.id, o.id, chave):
        return
    if a.acao == AutomacaoAcao.TAREFA:
        _criar_se_novo(a, o.id, chave, o.responsavel, _texto(a.titulo, o.titulo, _nome(o.organizacao)),
                       oportunidade=o, organizacao=o.organizacao, contato=o.contato)
    elif a.acao == AutomacaoAcao.RESPONSAVEL:
        novo = buscar(Usuario, a.usuario_id)
        if novo is None or not novo.ativo or novo.id == o.responsavel_id:
            return
        antes = o.responsavel.nome
        o.responsavel = novo
        _registrar_no_historico(o, f"Automação passou de {antes} para {novo.nome}.")
        _marcar(a, o.id, chave)
        _evento_oportunidade("oportunidade.atualizada", o)
    elif a.acao == AutomacaoAcao.ETAPA:
        destino = buscar(Etapa, a.etapa_destino_id)
        if destino is None or destino.id == o.etapa_id:
            return
        de = o.etapa
        _registrar_no_historico(o, f'Automação moveu de "{de.nome}" para "{destino.nome}".')
        # Inspeção do pipeline: avançou ou voltou, pela ordem do funil.
        inspecao.etapa(o, de, destino)
        o.etapa = destino
        _marcar(a, o.id, chave)
        _evento_oportunidade("oportunidade.etapa_mudou", o)
        ao_entrar_etapa(o)
    else:
        _mensagem_pronta(a, o, chave)


def _mensagem_pronta(a: Automacao, o: Oportunidade, chave: str) -> None:
    """Deixa na agenda do responsável uma atividade de e-mail/WhatsApp com o texto do modelo já preenchido."""
    m = buscar(ModeloMensagem, a.modelo_id)
    if m is None or not m.ativo or o.responsavel is None or not o.responsavel.ativo:
        return
    email = m.canal == ModeloMensagemCanal.EMAIL
    c = o.contato
    destino = None if c is None else c.email if email else (c.celular if c.celular is not None else c.telefone)
    empresa = db().get(Empresa, o.empresa_id)
    minha_empresa = "" if empresa is None else empresa.nome
    assunto = _preencher_modelo(m.assunto, o, minha_empresa)
    tem_assunto = assunto is not None and assunto.strip() != ""
    titulo = ("Enviar e-mail: " if email else "Enviar WhatsApp: ") + (assunto if tem_assunto else m.nome)
    corpo = ((f"Para: {destino}\n" if destino is not None else f"Contato sem {'e-mail' if email else 'telefone'} cadastrado.\n")
             + (f"Assunto: {assunto}\n" if email and tem_assunto else "")
             + "\n" + _preencher_modelo(m.corpo, o, minha_empresa)
             + f'\n\nMensagem pronta criada pela automação (modelo "{m.nome}").')
    _nova_atividade(AtividadeTipo.EMAIL if email else AtividadeTipo.WHATSAPP, titulo, o.responsavel, a.prazo_dias,
                    descricao=corpo[:4000], oportunidade=o, organizacao=o.organizacao, contato=c)
    _marcar(a, o.id, chave)


def _preencher_modelo(texto: str | None, o: Oportunidade, minha_empresa: str) -> str | None:
    """Mesmas variáveis dos modelos na tela de mensagem."""
    if texto is None:
        return None
    nome = "" if o.contato is None else o.contato.nome
    return (texto.replace("{primeiro_nome}", nome.split(" ")[0])
            .replace("{nome}", nome)
            .replace("{empresa}", "" if o.organizacao is None else o.organizacao.nome)
            .replace("{vendedor}", "" if o.responsavel is None else o.responsavel.nome)
            .replace("{minha_empresa}", minha_empresa))


def _registrar_no_historico(o: Oportunidade, texto: str) -> None:
    """Linha no histórico da oportunidade, em nome de quem fez a ação (ou do responsável, se não houver)."""
    logado = eu_ou_none()
    quem = (None if logado is None else buscar(Usuario, logado.id)) or o.responsavel
    db().add(HistoricoOportunidade(oportunidade=o, usuario=quem, texto=texto))


# ---------------------------------------------------------------- por tempo


def rodar_todas() -> None:
    """A cada hora (minuto 7, pelo trabalhador), para todas as empresas."""
    with como_sistema() as s:
        ids = list(s.execute(select(Empresa.id).order_by(Empresa.id)).scalars())
    total = 0
    for id_ in ids:
        try:
            with como_empresa(id_):
                total += varrer()
        except Exception as e:  # noqa: BLE001  uma empresa com problema não segura as outras
            log.exception("Automações da empresa %s falharam: %s", id_, e)
    if total > 0:
        log.info("Automações criaram %s tarefa(s).", total)


def rodar_agora() -> int:
    """ "Rodar agora" (gestão) para a empresa de quem pediu."""
    exigir_gestao()
    return varrer()


def varrer() -> int:
    """Roda as regras por tempo da empresa atual. Devolve quantas tarefas criou."""
    criadas = 0
    agora_ = agora()
    for a in _ativas(AutomacaoTipo.LEAD_PARADO):
        parados = db().execute(
            select(Lead).join(Lead.responsavel).where(
                Usuario.ativo.is_(True), Lead.status.in_((LeadStatus.NOVO, LeadStatus.EM_CONTATO)),
                Lead.atualizado_em < agora_ - dt.timedelta(days=a.dias))
            .order_by(Lead.atualizado_em).limit(LIMITE_POR_REGRA)).scalars().all()
        for x in parados:
            quem = x.razao_social if x.razao_social is not None else x.contato_nome if x.contato_nome is not None else f"Lead #{x.id}"
            descricao = (f"Lead parado há {a.dias}+ dias: {quem}"
                         + (f" · {x.telefone}" if x.telefone is not None else "") + (f" · {x.email}" if x.email is not None else "")
                         + "\nCriada automaticamente pela automação.")
            if _criar_se_novo(a, x.id, f"u{x.atualizado_em.date()}", x.responsavel, _texto(a.titulo, quem, quem),
                              organizacao=x.organizacao, descricao=descricao):
                criadas += 1
    for a in _ativas(AutomacaoTipo.OPORTUNIDADE_PARADA):
        paradas = db().execute(
            select(Oportunidade).join(Oportunidade.responsavel).where(
                Usuario.ativo.is_(True), Oportunidade.status == OportunidadeStatus.ABERTA,
                Oportunidade.atualizado_em < agora_ - dt.timedelta(days=a.dias))
            .order_by(Oportunidade.atualizado_em).limit(LIMITE_POR_REGRA)).scalars().all()
        for o in paradas:
            if _criar_se_novo(a, o.id, f"u{o.atualizado_em.date()}", o.responsavel,
                              _texto(a.titulo, o.titulo, _nome(o.organizacao)), oportunidade=o, organizacao=o.organizacao):
                criadas += 1
    periodicidade = _ativas(AutomacaoTipo.FORA_PERIODICIDADE)
    if periodicidade:
        clientes = db().execute(
            select(Organizacao).join(Organizacao.responsavel).where(
                Usuario.ativo.is_(True), Organizacao.periodicidade.is_not(None),
                Organizacao.situacao == OrganizacaoSituacao.CLIENTE).order_by(Organizacao.id)).scalars().all()
        fora = [o for o in clientes if _fora_da_periodicidade(o)][:LIMITE_POR_REGRA]
        for a in periodicidade:
            for o in fora:
                chave = "c" + ("nunca" if o.ultimo_contato is None else str(o.ultimo_contato))
                if _criar_se_novo(a, o.id, chave, o.responsavel, _texto(a.titulo, o.nome, o.nome), organizacao=o):
                    criadas += 1
    return criadas


def _fora_da_periodicidade(o: Organizacao) -> bool:
    from vantia.modulos.relacionamento.opcoes import PERIODICIDADES

    # Passou da periodicidade de contato sem falar com o cliente.
    dias = PERIODICIDADES.get(o.periodicidade)
    if dias is None:
        return False
    return o.ultimo_contato is None or o.ultimo_contato < hoje() - dt.timedelta(days=dias)


def _criar_se_novo(a: Automacao, alvo_id: int, chave: str, responsavel: Usuario | None, titulo: str,
                   descricao: str = "Criada automaticamente pela automação.", **vinculos) -> bool:
    if responsavel is None or not responsavel.ativo or _ja_executou(a.id, alvo_id, chave):
        return False
    _nova_atividade(AtividadeTipo.TAREFA, titulo, responsavel, a.prazo_dias, descricao=descricao, **vinculos)
    _marcar(a, alvo_id, chave)
    return True


def _nova_atividade(tipo: AtividadeTipo, titulo: str, responsavel: Usuario, prazo_dias: int, **campos) -> None:
    """Atividade pendente na agenda do responsável: para hoje vence às 18h; para outro dia, às 9h."""
    prazo = dt.datetime.combine(hoje() + dt.timedelta(days=prazo_dias), dt.time(18 if prazo_dias == 0 else 9, 0))
    t = Atividade(tipo=tipo, titulo=titulo[:160], responsavel=responsavel, criado_por=responsavel, prazo=prazo, **campos)
    db().add(t)
    db().flush()
    publicar("atividade.criada", {"id": t.id, "tipo": t.tipo, "titulo": t.titulo, "prazo": t.prazo,
                                  "responsavelId": t.responsavel_id, "oportunidadeId": t.oportunidade_id,
                                  "organizacaoId": t.organizacao_id, "automacao": True}, responsavel_id=t.responsavel_id)


def _texto(modelo: str, alvo: str | None, cliente: str | None) -> str:
    """Variáveis no título: {oportunidade}/{lead} e {cliente}."""
    return modelo.replace("{oportunidade}", alvo or "").replace("{lead}", alvo or "").replace("{cliente}", cliente or "").strip()


def _nome(o: Organizacao | None) -> str | None:
    return None if o is None else o.nome
