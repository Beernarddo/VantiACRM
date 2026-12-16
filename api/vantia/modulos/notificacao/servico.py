"""Sino do topo: o que é MEU e pede ação agora. Atividades atrasadas e de hoje, leads novos
aguardando primeiro contato, descontos para aprovar (ou recusados) e mensagens não lidas.
Nada é gravado: os avisos são calculados a partir das outras tabelas a cada consulta.
"""
from __future__ import annotations

import datetime as dt
import importlib

from sqlalchemy import func, select

from vantia.modelos import Atividade, AtividadeTipo, Lead, LeadStatus, Oportunidade, OportunidadeAprovacao, OportunidadeStatus
from vantia.nucleo.acesso import Escopo, eu, ve_tudo
from vantia.nucleo.comum import agora, hoje
from vantia.nucleo.db import db

MAX = 15
_TIPOS_DE_ATIVIDADE = {AtividadeTipo.TAREFA: "Tarefa", AtividadeTipo.REUNIAO: "Reunião", AtividadeTipo.LIGACAO: "Ligação",
                       AtividadeTipo.EMAIL: "E-mail", AtividadeTipo.WHATSAPP: "WhatsApp", AtividadeTipo.NOTA: "Nota"}


def _item(chave: str, tipo: str, titulo: str, detalhe: str, link: str, quando: dt.datetime | None) -> dict:
    """chave = identificador estável (o navegador usa para avisar só do que é novo)."""
    return {"chave": chave, "tipo": tipo, "titulo": titulo, "detalhe": detalhe, "link": link, "quando": quando}


def _de_outro_modulo(modulo: str, funcao: str):
    """Função do serviço de outro módulo (conversas, chat), ou None enquanto ele não existe."""
    try:
        return getattr(importlib.import_module(f"vantia.modulos.{modulo}.servico"), funcao, None)
    except ModuleNotFoundError as e:
        # Só a ausência do próprio módulo é tolerada; erro de importação dentro dele aparece.
        if e.name is None or not f"vantia.modulos.{modulo}.servico".startswith(e.name):
            raise
        return None


def _pendentes_entre(de: dt.datetime, ate: dt.datetime, usuario_id: int) -> tuple[list[Atividade], int]:
    """As primeiras MAX atividades pendentes da pessoa com prazo no intervalo, e o total."""
    filtro = (Atividade.concluida.is_(False), Atividade.prazo >= de, Atividade.prazo < ate, Atividade.responsavel_id == usuario_id)
    lista = list(db().execute(select(Atividade).where(*filtro).order_by(Atividade.prazo).limit(MAX)).scalars())
    total = db().execute(select(func.count()).select_from(Atividade).where(*filtro)).scalar_one()
    return lista, total


def _aprovacoes() -> list[dict]:
    """Gestão: descontos aguardando aprovação. Vendedor: descontos recusados nas suas oportunidades."""
    itens = []
    if ve_tudo():
        pendentes = db().execute(select(Oportunidade).where(
            Oportunidade.aprovacao_status == OportunidadeAprovacao.PENDENTE, Oportunidade.status == OportunidadeStatus.ABERTA,
            Escopo.visivel().filtrar(Oportunidade.responsavel_id)).order_by(Oportunidade.atualizado_em).limit(MAX)).scalars()
        for o in pendentes:
            pct = format(o.aprovacao_desconto.normalize(), "f").replace(".", ",")
            itens.append(_item(f"ap{o.id}-{o.aprovacao_desconto}", "APROVACAO", o.titulo,
                               f"Desconto de {pct}% aguardando aprovação · {o.responsavel.nome}",
                               f"#/oportunidade/{o.id}", o.atualizado_em))
    recusados = db().execute(select(Oportunidade).where(
        Oportunidade.aprovacao_status == OportunidadeAprovacao.RECUSADA, Oportunidade.status == OportunidadeStatus.ABERTA,
        Oportunidade.responsavel_id == eu().id).limit(MAX)).scalars()
    for o in recusados:
        itens.append(_item(f"rc{o.id}-{o.aprovacao_em.isoformat() if o.aprovacao_em else None}", "APROVACAO", o.titulo,
                           "Desconto recusado" + ("" if o.aprovacao_obs is None else f": {o.aprovacao_obs}"),
                           f"#/oportunidade/{o.id}", o.aprovacao_em))
    return itens


def _resumo(texto: str | None) -> str:
    t = texto or ""
    return t[:90] + "…" if len(t) > 90 else t


def _mensagens() -> list[dict]:
    """Mensagens de clientes recebidas e ainda não abertas (uma linha por número) e chat interno
    (uma linha por pessoa ou grupo com mensagem não lida)."""
    por_conversa: dict[str, dict] = {}
    nao_lidas = _de_outro_modulo("canal", "nao_lidas_minhas")
    for m in nao_lidas() if nao_lidas else ():
        contato = m.get("contato")
        nome = contato["nome"] if contato else (m.get("nomeExterno") or f"+{m['numero']}")
        por_conversa.setdefault(m["numero"], _item(f"m{m['id']}", "MENSAGEM", nome, _resumo(m.get("texto")),
                                                   f"#/conversas/{m['canal']}/{m['numero']}", m.get("criadoEm")))
    do_chat = _de_outro_modulo("chat", "nao_lidas_para_sino")
    # Cada linha do chat: (tipo, id, nome, texto, quando, id da mensagem).
    for c in do_chat() if do_chat else ():
        por_conversa.setdefault(f"{c[0]}:{c[1]}", _item(f"c{c[5]}", "MENSAGEM", c[2], _resumo(c[3]),
                                                        f"#/conversas/{c[0]}/{c[1]}", c[4]))
    return list(por_conversa.values())[:MAX]


def _onde(a: Atividade) -> str:
    if a.organizacao is not None:
        return a.organizacao.nome
    if a.oportunidade is not None:
        return a.oportunidade.titulo
    if a.contato is not None:
        return a.contato.nome
    return _TIPOS_DE_ATIVIDADE[a.tipo]


def _nome_lead(lead: Lead) -> str:
    return lead.razao_social or lead.contato_nome or f"Lead #{lead.id}"


def minhas() -> dict:
    meu_id = eu().id
    agora_ = agora()
    amanha = dt.datetime.combine(hoje() + dt.timedelta(days=1), dt.time.min)

    atrasadas, total_atrasadas = _pendentes_entre(dt.datetime(2000, 1, 1), agora_, meu_id)
    de_hoje, total_hoje = _pendentes_entre(agora_, amanha, meu_id)
    novos = list(db().execute(select(Lead).where(Lead.responsavel_id == meu_id, Lead.status == LeadStatus.NOVO)
                              .order_by(Lead.criado_em.desc()).limit(MAX)).scalars())

    itens = []
    for a in atrasadas:
        itens.append(_item(f"a{a.id}-atr", "ATRASADA", a.titulo, f"Atrasada · {_onde(a)}", "#/agenda/atrasadas", a.prazo))
    for a in de_hoje:
        itens.append(_item(f"a{a.id}-hoje", "HOJE", a.titulo, f"Hoje às {a.prazo:%H:%M} · {_onde(a)}", "#/agenda/hoje", a.prazo))
    for lead in novos:
        itens.append(_item(f"l{lead.id}", "LEAD_NOVO", _nome_lead(lead),
                           "Lead novo aguardando contato" + ("" if lead.interesse is None else f" · {lead.interesse}"),
                           "#/visao-geral/leads", lead.criado_em))

    aprovacoes = _aprovacoes()
    mensagens = _mensagens()
    # Na frente vêm as mensagens, depois as aprovações, depois o resto.
    # O sino só avisa coisas do sistema do cliente: o acesso do suporte da Vantia fica em
    # Configurações > Auditoria e no e-mail ao administrador, não aqui.
    itens = mensagens + aprovacoes + itens
    total = total_atrasadas + total_hoje + len(novos) + len(aprovacoes) + len(mensagens)
    # "Fora da periodicidade" saiu do produto; o campo continua na resposta (sempre 0) porque a tela lê.
    return {"total": total, "atrasadas": total_atrasadas, "hoje": total_hoje, "leadsNovos": len(novos),
            "foraPeriodicidade": 0, "itens": itens, "aprovacoes": len(aprovacoes)}
