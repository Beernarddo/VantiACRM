"""Leads: interessados ainda não qualificados. Quando qualifica, o lead vira oportunidade
("Gerar oportunidade") e fica CONVERTIDO. Vendedor só vê os próprios leads.

Lead SEM responsável fica na fila: só a gestão (administrador e gestor, com ou sem time) vê e
distribui, um a um, em massa (`atribuir`) ou pelo rodízio (`distribuir`)."""
from __future__ import annotations

import datetime as dt
import math
import re
from dataclasses import dataclass, replace
from decimal import Decimal

from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import joinedload

from vantia.modelos import CampoPersonalizadoEntidade, Contato, Lead, LeadStatus, Oportunidade, Organizacao, RegraPontuacao
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum import referencias as refs
from vantia.modulos.comum.extras import extras_ler
from vantia.modulos.distribuicao import servico as distribuicao
from vantia.modulos.lead import pontuacao
from vantia.modulos.lead.pontuacao import campos_disponiveis, listar, nota, regras, salvar  # noqa: F401  (PontuacaoService, reexportado)
from vantia.modulos.organizacao import servico as organizacoes
from vantia.nucleo.acesso import Escopo, exigir_gestao, exigir_ver, ve_tudo
from vantia.nucleo.comum import TAMANHO_PAGINA, Req, buscar, email_valido, exigir, like, max_tam, pagina_de, paginar, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import conflito, invalido
from vantia.nucleo.eventos import publicar

Status = LeadStatus
# A lista por nota ordena em memória: no máximo estes leads do filtro.
MAX_POR_NOTA = 5000
# Atribuir/distribuir em massa: no máximo estes leads por chamada.
MAX_EM_MASSA = 500


class LeadReq(Req):
    codigo_externo: str | None = None
    razao_social: str | None = None
    cnpj: str | None = None
    contato_nome: str | None = None
    telefone: str | None = None
    email: str | None = None
    interesse: str | None = None
    status: str | None = None
    campanha: str | None = None
    origem: str | None = None
    observacoes: str | None = None
    # Gestão: `responsavelId: null` MANDADO no corpo = lead sem responsável (fila). Não mandar o
    # campo é o de sempre: rodízio ou quem cria (na edição, mantém o responsável atual).
    responsavel_id: int | None = None
    extras: dict | None = None


class AtribuirReq(Req):
    """Atribuição em massa (gestão): estes leads passam para o responsável escolhido."""

    ids: list[int] | None = None
    responsavel_id: int | None = None


class DistribuirReq(Req):
    """Leads da fila (sem responsável) a passar pelo rodízio."""

    ids: list[int] | None = None


class ConverterReq(Req):
    """Dados opcionais da oportunidade gerada a partir do lead."""

    etapa_id: int | None = None
    valor: Decimal | None = None
    mensalidade: Decimal | None = None
    instalacao: Decimal | None = None
    tipo: str | None = None
    previsao_fechamento: dt.date | None = None


@dataclass(frozen=True)
class Filtro:
    """status: NOVO, EM_CONTATO, QUALIFICADO, CONVERTIDO, DESCARTADO ou TODOS. de/ate = inclusão (inclusivas).
    sem_responsavel: só a fila (leads sem responsável); para vendedor não devolve nada."""

    status: str | None = None
    q: str | None = None
    responsavel_id: int | None = None
    interesse: str | None = None
    campanha: str | None = None
    de: dt.date | None = None
    ate: dt.date | None = None
    sem_responsavel: bool = False


def _status_do_corpo(valor: str | None) -> LeadStatus | None:
    """Status desconhecido no corpo é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return Status[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def validar(r: LeadReq) -> None:
    """As conferências de formato que a tela espera (o @Valid do Java)."""
    _status_do_corpo(r.status)
    max_tam(r.codigo_externo, 80, "Código externo muito longo.")
    exigir(r.razao_social, "Informe a razão social.")
    max_tam(r.razao_social, 160, "Razão social muito longa.")
    max_tam(r.cnpj, 20, "CNPJ inválido.")
    max_tam(r.contato_nome, 120, "Nome do contato muito longo.")
    max_tam(r.telefone, 30, "Telefone muito longo.")
    email_valido(r.email)
    max_tam(r.email, 160, "E-mail muito longo.")
    max_tam(r.interesse, 120, "Interesse muito longo.")
    max_tam(r.campanha, 80, "Campanha muito longa.")
    max_tam(r.origem, 60, "Origem muito longa.")
    max_tam(r.observacoes, 2000, "Observações muito longas.")


def validar_conversao(r: ConverterReq | None) -> None:
    if r is None:
        return
    for v in (r.valor, r.mensalidade, r.instalacao):
        if v is not None and (v < 0 or not organizacoes.cabe_em_digitos(v, 13, 2)):
            raise invalido("Valor inválido.")
    max_tam(r.tipo, 30, "Tipo muito longo.")


def dto(l: Lead, regras_: list[RegraPontuacao] | None = None) -> dict:
    """`regras_`: as regras da nota já carregadas (para listas); sem elas, lê do banco."""
    return {"id": l.id, "codigoExterno": l.codigo_externo, "razaoSocial": l.razao_social, "cnpj": l.cnpj,
            "contatoNome": l.contato_nome, "telefone": l.telefone, "email": l.email, "interesse": l.interesse,
            "status": l.status, "campanha": l.campanha, "origem": l.origem, "observacoes": l.observacoes,
            "responsavel": ref(l.responsavel), "organizacao": ref(l.organizacao), "oportunidadeId": l.oportunidade_id,
            "criadoEm": l.criado_em, "atualizadoEm": l.atualizado_em, "extras": extras_ler(l.extras),
            "pontuacao": pontuacao.nota(l, pontuacao.regras() if regras_ is None else regras_)}


def _evento(tipo: str, l: Lead, **mais) -> None:
    publicar(tipo, {"id": l.id, "codigoExterno": l.codigo_externo, "razaoSocial": l.razao_social, "cnpj": l.cnpj,
                    "status": l.status, "origem": l.origem, "campanha": l.campanha, "interesse": l.interesse,
                    "responsavelId": l.responsavel_id, **mais}, responsavel_id=l.responsavel_id)


def _buscar(id_: int | None) -> Lead:
    l = buscar(Lead, id_, "Lead")
    exigir_ver(l.responsavel_id, "Lead")
    return l


# ---------------------------------------------------------------- consultas usadas também por outros módulos


def da_oportunidade(oportunidade_id: int) -> list[Lead]:
    return list(db().execute(select(Lead).where(Lead.oportunidade_id == oportunidade_id)).scalars())


def por_codigo_externo(codigo: str) -> Lead | None:
    return db().execute(select(Lead).where(Lead.codigo_externo == codigo)).scalars().first()


# ---------------------------------------------------------------- lista


def _status_do_filtro(s: str | None) -> LeadStatus | None:
    if s is None or not s.strip() or s.upper() == "TODOS":
        return None
    try:
        return Status[s.upper()]
    except KeyError:
        raise invalido("Status de lead inválido.") from None


def _escopo(f: Filtro):
    """Quem vê o quê: o escopo de sempre (Escopo) e, para a gestão, também a fila de leads sem
    responsável. Vendedor nunca vê a fila; gestor com time vê a equipe dele e a fila."""
    if f.sem_responsavel:
        return Lead.responsavel_id.is_(None) if ve_tudo() else false()
    visivel = Escopo.visivel()
    # Pedir para ver alguém fora do próprio escopo não abre nada: o filtro é ignorado.
    if f.responsavel_id is not None and f.responsavel_id > 0 and visivel.inclui(f.responsavel_id):
        return Lead.responsavel_id == f.responsavel_id
    if visivel.todos or not ve_tudo():
        return visivel.filtrar(Lead.responsavel_id)
    return or_(visivel.filtrar(Lead.responsavel_id), Lead.responsavel_id.is_(None))


def _condicoes(f: Filtro) -> list:
    q = like(f.q)
    p = [_escopo(f)]
    status = _status_do_filtro(f.status)
    if status is not None:
        p.append(Lead.status == status)
    if texto(f.interesse) is not None:
        p.append(func.lower(Lead.interesse) == f.interesse.strip().lower())
    if texto(f.campanha) is not None:
        p.append(func.lower(Lead.campanha) == f.campanha.strip().lower())
    if f.de is not None:
        p.append(Lead.criado_em >= dt.datetime.combine(f.de, dt.time.min))
    if f.ate is not None:
        p.append(Lead.criado_em < dt.datetime.combine(f.ate + dt.timedelta(days=1), dt.time.min))
    if q != "%":
        p.append(or_(func.lower(Lead.razao_social).like(q),
                     func.lower(func.coalesce(Lead.codigo_externo, "")).like(q),
                     func.lower(func.coalesce(Lead.contato_nome, "")).like(q),
                     func.lower(func.coalesce(Lead.email, "")).like(q),
                     func.coalesce(Lead.telefone, "").like(q),
                     # O CNPJ é gravado só com dígitos: a busca aceita com pontuação.
                     func.coalesce(Lead.cnpj, "").like(re.sub(r"[./-]", "", q))))
    return p


def _consulta(f: Filtro):
    return (select(Lead).options(joinedload(Lead.responsavel), joinedload(Lead.organizacao)).where(*_condicoes(f))
            .order_by(Lead.criado_em.desc(), Lead.id.desc()))


def pesquisar(f: Filtro, pagina: int | None) -> dict:
    regras_ = pontuacao.regras()
    return paginar(_consulta(f), pagina, lambda l: dto(l, regras_))


def pesquisar_por_nota(f: Filtro, pagina: int | None) -> dict:
    """Lista ordenada pela nota (maior primeiro). Ordena em memória até 5000 leads do filtro."""
    regras_ = pontuacao.regras()
    todos = [dto(l, regras_) for l in db().execute(_consulta(f).limit(MAX_POR_NOTA)).scalars()]
    todos.sort(key=lambda d: -(-1 if d["pontuacao"] is None else d["pontuacao"]))
    p = 0 if pagina is None or pagina < 0 else pagina
    ini = min(p * TAMANHO_PAGINA, len(todos))
    return pagina_de(todos[ini:ini + TAMANHO_PAGINA], p, len(todos))


def resumo(f: Filtro) -> dict:
    """Contagem por status (o filtro de status não entra: o resumo mostra todos).
    `semResponsavel`: o tamanho da fila com os mesmos filtros de busca, interesse, campanha e
    período (sem o de responsável); para vendedor é sempre 0."""
    condicoes = _condicoes(replace(f, status=None))
    fila = 0
    if ve_tudo():
        na_fila = _condicoes(replace(f, status=None, responsavel_id=None, sem_responsavel=True))
        fila = db().execute(select(func.count()).select_from(Lead).where(*na_fila)).scalar_one()
    n = {s: 0 for s in Status}
    n.update(dict(db().execute(select(Lead.status, func.count()).where(*condicoes).group_by(Lead.status)).all()))
    fechados = n[Status.CONVERTIDO] + n[Status.DESCARTADO]
    conversao = None if fechados == 0 else math.floor(100 * n[Status.CONVERTIDO] / fechados + 0.5)
    return {"total": sum(n.values()), "novos": n[Status.NOVO], "emContato": n[Status.EM_CONTATO],
            "qualificados": n[Status.QUALIFICADO], "convertidos": n[Status.CONVERTIDO],
            "descartados": n[Status.DESCARTADO], "conversao": conversao, "semResponsavel": fila}


def opcoes() -> dict:
    def distintos(coluna) -> list[str]:
        return list(db().execute(select(coluna).where(coluna.is_not(None)).distinct().order_by(coluna)).scalars())

    return {"interesses": distintos(Lead.interesse), "campanhas": distintos(Lead.campanha)}


def detalhe(id_: int) -> dict:
    return dto(_buscar(id_))


# ---------------------------------------------------------------- cadastro


def criar(r: LeadReq) -> dict:
    status = _status_do_corpo(r.status)
    if _pediu_fila(r):
        responsavel = None
    else:
        # Sem responsável escolhido por gestão/admin/integração: rodízio de leads (se houver regra que sirva).
        rodizio = distribuicao.escolher(r.origem, r.campanha, r.interesse) if r.responsavel_id is None and ve_tudo() else None
        responsavel = rodizio or refs.responsavel(r.responsavel_id)
    l = Lead(razao_social=r.razao_social.strip(), responsavel=responsavel)
    _preencher(l, r)
    if status is not None and status != Status.CONVERTIDO:
        l.status = status
    db().add(l)
    db().flush()
    _evento("lead.criado", l)
    return dto(l)


def atualizar(id_: int, r: LeadReq) -> dict:
    status = _status_do_corpo(r.status)
    l = _buscar(id_)
    l.razao_social = r.razao_social.strip()
    _preencher(l, r)
    if ve_tudo() and r.responsavel_id is not None:
        l.responsavel = refs.responsavel(r.responsavel_id)
    elif _pediu_fila(r):
        l.responsavel = None
    # CONVERTIDO só pela conversão; e lead convertido não volta de status pela edição.
    if status is not None and status != Status.CONVERTIDO and l.status != Status.CONVERTIDO:
        l.status = status
    db().flush()
    _evento("lead.atualizado", l)
    return dto(l)


def excluir(id_: int) -> None:
    l = _buscar(id_)
    if l.status == Status.CONVERTIDO:
        raise conflito("Lead já convertido em oportunidade não pode ser excluído.")
    dados = {"id": l.id, "codigoExterno": l.codigo_externo, "razaoSocial": l.razao_social}
    responsavel_id = l.responsavel_id
    db().delete(l)
    db().flush()
    anotar("EXCLUSAO", f"Lead #{dados['id']} {dados['razaoSocial']}")
    publicar("lead.excluido", dados, responsavel_id=responsavel_id)


def converter(id_: int, r: ConverterReq | None) -> dict:
    """Gera a oportunidade a partir do lead: acha a empresa pelo CNPJ (ou cadastra), cria o
    contato (se o lead tiver nome de contato) e a oportunidade, e marca o lead CONVERTIDO."""
    l = _buscar(id_)
    if l.status == Status.CONVERTIDO:
        raise conflito("Este lead já virou oportunidade.")
    if l.responsavel_id is None:
        # Lead da fila: quem converte assume o lead, e a oportunidade (com a empresa e o contato) nasce dele.
        l.responsavel = refs.eu_usuario()
        db().flush()
    # Oportunidade é de outro grupo de módulos: import na hora.
    from vantia.modulos.oportunidade import servico as oportunidades

    org = l.organizacao
    if org is None and l.cnpj is not None:
        org = next(iter(organizacoes.por_documento(l.cnpj)), None)
    org_nova = org is None
    if org_nova:
        org = Organizacao(nome=l.razao_social, documento=l.cnpj, telefone=l.telefone, email=l.email,
                          responsavel=l.responsavel)
        db().add(org)
    contato = None
    if l.contato_nome is not None:
        contato = Contato(nome=l.contato_nome, telefone=l.telefone, email=l.email, organizacao=org,
                          responsavel=l.responsavel)
        db().add(contato)
    db().flush()
    if org_nova:
        publicar("organizacao.criada", {"id": org.id, "nome": org.nome, "documento": org.documento,
                                        "situacao": org.situacao, "responsavelId": org.responsavel_id})
    if contato is not None:
        publicar("contato.criado", {"id": contato.id, "nome": contato.nome, "email": contato.email,
                                    "telefone": contato.telefone, "celular": None, "organizacaoId": org.id,
                                    "responsavelId": contato.responsavel_id})
    titulo = (("" if l.interesse is None else l.interesse + " - ") + l.razao_social)[:160]
    r = r or ConverterReq()
    op = oportunidades.criar(oportunidades.OportunidadeReq(
        titulo=titulo, valor=r.valor, etapa_id=r.etapa_id, organizacao_id=org.id,
        contato_id=None if contato is None else contato.id, responsavel_id=l.responsavel_id,
        previsao_fechamento=r.previsao_fechamento, origem=l.origem if l.origem is not None else l.campanha,
        codigo_externo=None, produto=l.interesse, tipo=r.tipo, mensalidade=r.mensalidade,
        instalacao=r.instalacao, extras=None))
    criada = buscar(Oportunidade, op["id"])
    criada.lead_id = l.id
    l.organizacao = org
    l.oportunidade_id = criada.id
    l.status = Status.CONVERTIDO
    db().flush()
    _evento("lead.convertido", l, oportunidadeId=criada.id, organizacaoId=org.id)
    return oportunidades.dto(criada)


# ---------------------------------------------------------------- fila (leads sem responsável)


def _pediu_fila(r: LeadReq) -> bool:
    """A gestão mandou `responsavelId: null` de propósito? (não mandar o campo não é pedir a fila)"""
    return ve_tudo() and r.responsavel_id is None and r.informado("responsavel_id")


def _selecionados(ids: list[int] | None) -> tuple[list[Lead], int]:
    """Os leads pedidos que quem está logado enxerga (os demais respondem como inexistentes) e
    quantos foram pedidos. Dos mais antigos para os mais novos: é a ordem em que o rodízio anda."""
    exigir_gestao()
    pedidos = list(dict.fromkeys(ids or []))
    if not pedidos:
        raise invalido("Selecione pelo menos um lead.")
    if len(pedidos) > MAX_EM_MASSA:
        raise invalido(f"No máximo {MAX_EM_MASSA} leads por vez.")
    escopo = Escopo.visivel()
    achados = db().execute(select(Lead).where(Lead.id.in_(pedidos)).order_by(Lead.criado_em, Lead.id)).scalars()
    return [l for l in achados if l.responsavel_id is None or escopo.inclui(l.responsavel_id)], len(pedidos)


def atribuir(r: AtribuirReq) -> dict:
    """Gestão: passa os leads escolhidos (da fila ou de alguém) para um responsável."""
    leads, pedidos = _selecionados(r.ids)
    if r.responsavel_id is None:
        raise invalido("Escolha o responsável.")
    novo = refs.responsavel(r.responsavel_id)
    mudados = [l for l in leads if l.responsavel_id != novo.id]
    for l in mudados:
        l.responsavel = novo
    db().flush()
    for l in mudados:
        _evento("lead.atualizado", l)
    return {"atribuidos": len(leads), "ignorados": pedidos - len(leads), "responsavel": ref(novo)}


def distribuir(r: DistribuirReq) -> dict:
    """Gestão: aplica o rodízio (Configurações › Distribuição de leads) aos leads da fila
    escolhidos. Lead que já tem responsável não muda; lead que nenhuma regra atende continua na fila."""
    leads, pedidos = _selecionados(r.ids)
    if not distribuicao.ativo():
        raise invalido("Não há rodízio ativo. Configure em Configurações › Distribuição de leads.")
    fila = [l for l in leads if l.responsavel_id is None]
    distribuidos = []
    for l in fila:
        escolhido = distribuicao.escolher(l.origem, l.campanha, l.interesse)
        if escolhido is not None:
            l.responsavel = escolhido
            distribuidos.append(l)
    db().flush()
    for l in distribuidos:
        _evento("lead.atualizado", l)
    return {"distribuidos": len(distribuidos), "semRegra": len(fila) - len(distribuidos),
            "ignorados": pedidos - len(fila)}


def _preencher(l: Lead, r: LeadReq) -> None:
    codigo = texto(r.codigo_externo)
    if codigo is not None and codigo != l.codigo_externo:
        outro = por_codigo_externo(codigo)
        if outro is not None and outro.id != l.id:
            raise conflito(f'Já existe um lead com o código "{codigo}".')
    l.codigo_externo = codigo
    cnpj = texto(r.cnpj)
    l.cnpj = None if cnpj is None else re.sub(r"\D", "", cnpj)
    l.contato_nome = texto(r.contato_nome)
    l.telefone = texto(r.telefone)
    l.email = texto(r.email)
    l.interesse = texto(r.interesse)
    l.campanha = texto(r.campanha)
    l.origem = texto(r.origem)
    l.observacoes = texto(r.observacoes)
    l.extras = campos.aplicar(CampoPersonalizadoEntidade.LEAD, l.extras, r.extras)
