"""Oportunidades: quadro (kanban), tabela do CRM, detalhe, edição, mudança de etapa e fechamento.

Vendedor só vê a própria carteira (Escopo); gestor vê a equipe; administrador vê tudo.
Serviços secundários do pacote: campos.py (CamposDaOportunidade), inspecao.py (InspecaoService),
prioridade.py (PrioridadeService) e consultas.py (o que era o OportunidadeRepository).
"""
from __future__ import annotations

import datetime as dt
import importlib
import math
import re
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Any, Iterable, NamedTuple

from sqlalchemy import case, delete, func, or_, select, update

from vantia.modelos import (
    Anexo,
    Atividade,
    CampoPersonalizadoEntidade,
    Etapa,
    EventoOportunidade,
    EventoOportunidadeTipo,
    HistoricoOportunidade,
    ItemOportunidade,
    Lead,
    LeadStatus,
    Oportunidade,
    OportunidadeAprovacao,
    OportunidadeCategoria,
    OportunidadeStatus,
    Organizacao,
)
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.campo import servico as campos_personalizados
from vantia.modulos.comum import referencias as refs
from vantia.modulos.comum.extras import extras_ler
from vantia.modulos.funil import servico as funil
from vantia.modulos.oportunidade import campos as campos_op
from vantia.modulos.oportunidade import consultas, inspecao
from vantia.modulos.perda import servico as motivos_perda
from vantia.nucleo.acesso import Escopo, exigir_gestao, exigir_ver, ve_tudo
from vantia.nucleo.comum import Req, agora, exigir, hoje, like, max_tam, paginar, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.eventos import publicar

Status = OportunidadeStatus


class OportunidadeReq(Req):
    titulo: str | None = None
    valor: Decimal | None = None
    etapa_id: int | None = None
    organizacao_id: int | None = None
    contato_id: int | None = None
    responsavel_id: int | None = None
    previsao_fechamento: dt.date | None = None
    origem: str | None = None
    codigo_externo: str | None = None
    produto: str | None = None
    tipo: str | None = None
    mensalidade: Decimal | None = None
    instalacao: Decimal | None = None
    extras: dict[str, Any] | None = None


@dataclass(frozen=True)
class Filtro:
    """Filtros da tabela do CRM. Datas = data de inclusão (inclusivas)."""

    status: str | None = None
    q: str | None = None
    responsavel_id: int | None = None
    etapa_id: int | None = None
    produto: str | None = None
    de: dt.date | None = None
    ate: dt.date | None = None


class ResumoAtividades(NamedTuple):
    """Atividades de cada oportunidade: última concluída, próxima pendente e quantas pendentes."""

    ultima_concluida: dt.datetime | None
    proximo_prazo: dt.datetime | None
    pendentes: int


# ---------------------------------------------------------------- validação e formatos


def dinheiro(v: Decimal | None, negativo: str, invalido_: str) -> None:
    """O @DecimalMin("0") + @Digits(integer = 13, fraction = 2) do Java."""
    if v is None:
        return
    if not v.is_finite():
        raise invalido(invalido_)
    if v < 0:
        raise invalido(negativo)
    _, digitos, expoente = v.as_tuple()
    casas = max(0, -expoente)
    if casas > 2 or len(digitos) - casas > 13:
        raise invalido(invalido_)


def validar(r: OportunidadeReq) -> None:
    """A validação do corpo que o controller Java fazia (@Valid). Quem chama criar/atualizar de outro
    serviço (lead, integração, loja) não passa por aqui, como no Java."""
    exigir(r.titulo, "Dê um título para a oportunidade.")
    max_tam(r.titulo, 160, "Título muito longo.")
    dinheiro(r.valor, "O valor não pode ser negativo.", "Valor inválido.")
    max_tam(r.origem, 60, "Origem muito longa.")
    max_tam(r.codigo_externo, 80, "Código externo muito longo.")
    max_tam(r.produto, 120, "Produto muito longo.")
    max_tam(r.tipo, 30, "Tipo muito longo.")
    dinheiro(r.mensalidade, "A mensalidade não pode ser negativa.", "Mensalidade inválida.")
    dinheiro(r.instalacao, "A instalação não pode ser negativa.", "Instalação inválida.")


def _pct(v: Decimal) -> str:
    """ "12,5%": percentual sem zeros à direita, com vírgula."""
    return format(v.normalize(), "f").replace(".", ",") + "%"


def reais(v: Decimal) -> str:
    """ "R$ 1.500,00", como o NumberFormat pt-BR do Java (com espaço que não quebra depois do R$)."""
    q = Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    numero = f"{abs(q):,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")
    return ("-" if q < 0 else "") + "R$\u00a0" + numero


def arredondar(x: float) -> int:
    """O Math.round do Java (meio para cima)."""
    return math.floor(x + 0.5)


def nome_categoria(c: OportunidadeCategoria) -> str:
    return {OportunidadeCategoria.PIPELINE: "Pipeline", OportunidadeCategoria.MELHOR_CASO: "Melhor caso",
            OportunidadeCategoria.COMPROMISSO: "Compromisso", OportunidadeCategoria.OMITIDA: "Fora da previsão"}[c]


def dto(o: Oportunidade, ativ: ResumoAtividades | None = None) -> dict:
    """ultimaAtividade = o mais recente entre a última edição da oportunidade e a última atividade concluída.
    esfriando = aberta e sem atividade há {diasEsfriar da etapa} dias ou mais."""
    aberta = o.status == Status.ABERTA
    vencida = aberta and o.previsao_fechamento is not None and o.previsao_fechamento < hoje()
    ultima = o.atualizado_em
    if ativ is not None and ativ.ultima_concluida is not None and (ultima is None or ativ.ultima_concluida > ultima):
        ultima = ativ.ultima_concluida
    dias = 0 if ultima is None else max(0, (hoje() - ultima.date()).days)
    limite = o.etapa.dias_esfriar
    esfriando = aberta and limite is not None and dias >= limite
    return {"id": o.id, "codigoExterno": o.codigo_externo, "titulo": o.titulo, "produto": o.produto, "tipo": o.tipo,
            "mensalidade": o.mensalidade, "instalacao": o.instalacao, "valor": o.valor, "status": o.status,
            "etapa": ref(o.etapa), "probabilidade": o.etapa.probabilidade,
            "organizacao": ref(o.organizacao), "cnpj": None if o.organizacao is None else o.organizacao.documento,
            "contato": ref(o.contato), "responsavel": ref(o.responsavel),
            "previsaoFechamento": o.previsao_fechamento, "previsaoVencida": vencida, "origem": o.origem,
            "motivoPerda": o.motivo_perda, "detalhePerda": o.detalhe_perda, "leadId": o.lead_id,
            "etapaDesde": o.etapa_desde, "fechadaEm": o.fechada_em, "criadoEm": o.criado_em, "atualizadoEm": o.atualizado_em,
            "extras": extras_ler(o.extras),
            "ultimaAtividade": ultima, "diasSemAtividade": dias, "esfriando": esfriando,
            "proximaTarefa": None if ativ is None else ativ.proximo_prazo, "tarefasPendentes": 0 if ativ is None else ativ.pendentes,
            "categoria": o.categoria, "aprovacao": o.aprovacao_status, "aprovacaoDesconto": o.aprovacao_desconto,
            "aprovacaoObs": o.aprovacao_obs, "aprovacaoEm": o.aprovacao_em}


def _historico_dto(h: HistoricoOportunidade) -> dict:
    return {"id": h.id, "texto": h.texto, "usuario": ref(h.usuario), "criadoEm": h.criado_em}


def _etapas_em_ordem() -> list[Etapa]:
    return list(db().execute(select(Etapa).order_by(Etapa.ordem, Etapa.id)).scalars())


# ---------------------------------------------------------------- outros módulos e eventos


def _de_outro_modulo(modulo: str, funcao: str):
    """Função do serviço de um módulo de outro grupo (automações, organizações), ou None enquanto ele não existe."""
    try:
        return getattr(importlib.import_module(f"vantia.modulos.{modulo}.servico"), funcao, None)
    except ModuleNotFoundError as e:
        # Só a ausência do próprio módulo é tolerada; erro de importação dentro dele aparece.
        if e.name is None or not f"vantia.modulos.{modulo}.servico".startswith(e.name):
            raise
        return None


def _automacao(funcao: str, *args) -> None:
    f = _de_outro_modulo("automacao", funcao)
    if f is not None:
        f(*args)


def _evento(tipo: str, o: Oportunidade, **mais) -> None:
    publicar(tipo, {"id": o.id, "titulo": o.titulo, "valor": o.valor, "status": o.status,
                    "etapaId": o.etapa.id, "etapa": o.etapa.nome, "responsavelId": o.responsavel.id,
                    "organizacaoId": None if o.organizacao is None else o.organizacao.id,
                    "contatoId": None if o.contato is None else o.contato.id,
                    "codigoExterno": o.codigo_externo, **mais}, responsavel_id=o.responsavel.id)


def _foto(o: Oportunidade) -> tuple:
    """O que conta como "dados da oportunidade" para o evento oportunidade.atualizada."""
    return (o.titulo, o.valor, o.etapa.id, o.responsavel.id, o.previsao_fechamento,
            None if o.organizacao is None else o.organizacao.id, None if o.contato is None else o.contato.id,
            o.origem, o.codigo_externo, o.produto, o.tipo, o.mensalidade, o.instalacao, o.extras)


# ---------------------------------------------------------------- leitura


def resumo_atividades(ops: Iterable[Oportunidade]) -> dict[int, ResumoAtividades]:
    m: dict[int, ResumoAtividades] = {}
    ids = [o.id for o in ops]
    for i in range(0, len(ids), 500):
        linhas = db().execute(
            select(Atividade.oportunidade_id, func.max(Atividade.concluida_em),
                   func.min(case((Atividade.concluida.is_(False), Atividade.prazo))),
                   func.sum(case((Atividade.concluida.is_(False), 1), else_=0)))
            .where(Atividade.oportunidade_id.in_(ids[i:i + 500])).group_by(Atividade.oportunidade_id))
        for op_id, ultima, proximo, pendentes in linhas:
            m[op_id] = ResumoAtividades(ultima, proximo, int(pendentes or 0))
    return m


def quadro(responsavel_id: int | None) -> list[dict]:
    """Quadro (kanban): oportunidades abertas por etapa. Gestor/admin podem filtrar por responsável."""
    abertas = consultas.abertas(Escopo.com_filtro(responsavel_id))
    ativ = resumo_atividades(abertas)
    por_etapa: dict[int, list[dict]] = {}
    for o in abertas:
        por_etapa.setdefault(o.etapa_id, []).append(dto(o, ativ.get(o.id)))
    colunas = []
    for e in _etapas_em_ordem():
        ops = por_etapa.get(e.id, [])
        colunas.append({"etapa": funil.dto(e), "oportunidades": ops, "total": sum((x["valor"] for x in ops), Decimal("0"))})
    return colunas


def _status_de(status: str | None) -> list[OportunidadeStatus]:
    s = "TODAS" if status is None else status.upper()
    return [Status[s]] if s in ("ABERTA", "GANHA", "PERDIDA") else list(Status)


def _filtros(f: Filtro, status: list[OportunidadeStatus]) -> list:
    """Condições da tabela do CRM (a consulta precisa do outerjoin com Organizacao)."""
    resp = Escopo.com_filtro(f.responsavel_id)
    q = like(f.q)
    p = [Oportunidade.status.in_(status), resp.filtrar(Oportunidade.responsavel_id)]
    if f.etapa_id is not None:
        p.append(Oportunidade.etapa_id == f.etapa_id)
    if texto(f.produto) is not None:
        p.append(func.lower(Oportunidade.produto) == f.produto.strip().lower())
    if f.de is not None:
        p.append(Oportunidade.criado_em >= dt.datetime.combine(f.de, dt.time.min))
    if f.ate is not None:
        p.append(Oportunidade.criado_em < dt.datetime.combine(f.ate + dt.timedelta(days=1), dt.time.min))
    if q != "%":
        p.append(or_(func.lower(Oportunidade.titulo).like(q),
                     func.lower(func.coalesce(Oportunidade.codigo_externo, "")).like(q),
                     func.lower(func.coalesce(Oportunidade.produto, "")).like(q),
                     func.lower(func.coalesce(Organizacao.nome, "")).like(q),
                     func.coalesce(Organizacao.documento, "").like(re.sub(r"[./-]", "", q))))
    return p


def pesquisar(f: Filtro, pagina: int | None) -> dict:
    consulta = (select(Oportunidade).outerjoin(Organizacao, Oportunidade.organizacao_id == Organizacao.id)
                .where(*_filtros(f, _status_de(f.status))).options(*consultas.JUNTA)
                .order_by(Oportunidade.criado_em.desc(), Oportunidade.id.desc()))
    pag = paginar(consulta, pagina, lambda o: o)
    ativ = resumo_atividades(pag["itens"])
    pag["itens"] = [dto(o, ativ.get(o.id)) for o in pag["itens"]]
    return pag


def resumo(f: Filtro) -> dict:
    """Números dos cartões da tabela do CRM, com os mesmos filtros (menos o de status)."""
    linhas = db().execute(select(Oportunidade.status, Oportunidade.valor)
                          .outerjoin(Organizacao, Oportunidade.organizacao_id == Organizacao.id)
                          .where(*_filtros(f, list(Status)))).all()
    abertas = ganhas = perdidas = 0
    total = aberto = ganho = Decimal("0")
    for status, valor in linhas:
        total += valor
        if status == Status.ABERTA:
            abertas += 1
            aberto += valor
        elif status == Status.GANHA:
            ganhas += 1
            ganho += valor
        else:
            perdidas += 1
    conversao = None if ganhas + perdidas == 0 else arredondar(100.0 * ganhas / (ganhas + perdidas))
    return {"total": len(linhas), "abertas": abertas, "ganhas": ganhas, "perdidas": perdidas, "valorTotal": total,
            "valorAberto": aberto, "valorGanho": ganho, "conversao": conversao}


def produtos() -> list[str]:
    return list(db().execute(select(Oportunidade.produto).where(Oportunidade.produto.is_not(None))
                             .distinct().order_by(Oportunidade.produto)).scalars())


def detalhe(id_: int) -> dict:
    # Import aqui: o serviço de atividades depende deste (a atividade confere a oportunidade vinculada).
    from vantia.modulos.atividade import servico as atividades

    o = buscar(id_)
    historico = db().execute(select(HistoricoOportunidade).where(HistoricoOportunidade.oportunidade_id == id_)
                             .order_by(HistoricoOportunidade.criado_em.desc(), HistoricoOportunidade.id.desc())).scalars()
    return {"oportunidade": dto(o, resumo_atividades([o]).get(o.id)),
            "historico": [_historico_dto(h) for h in historico],
            "atividades": [atividades.dto(a) for a in atividades.da_oportunidade(id_, Escopo.visivel())],
            "etapas": [funil.dto(e) for e in _etapas_em_ordem()]}


def buscar(id_: int | None) -> Oportunidade:
    """Busca respeitando empresa (o banco) e carteira (vendedor só vê as próprias)."""
    o = None if id_ is None else db().get(Oportunidade, id_)
    if o is None:
        raise NegocioException.nao_encontrado("Oportunidade")
    exigir_ver(o.responsavel_id, "Oportunidade")
    return o


# ---------------------------------------------------------------- campos e automações


def preenchidos(o: Oportunidade) -> set[str]:
    """Campos preenchidos agora (antes de uma edição, para o gatilho "campo preenchido")."""
    return campos_op.preenchidos(o)


def apos_editar(o: Oportunidade, antes: set[str]) -> None:
    """Depois de editar (aqui ou na proposta): dispara as automações dos campos que passaram a ficar preenchidos."""
    novos = campos_op.preenchidos(o) - set(antes)
    if novos:
        _automacao("ao_preencher", o, novos)


def _exigir_campos_para_entrar(o: Oportunidade, nova: Etapa) -> None:
    """Ao avançar no funil, exige os campos obrigatórios da etapa de destino e das etapas puladas.
    Voltar de etapa não exige nada. 422 com a lista do que falta."""
    de = o.etapa.ordem
    if nova.ordem <= de:
        return
    exigidos: dict[str, None] = {}
    for e in _etapas_em_ordem():
        if de < e.ordem <= nova.ordem:
            exigidos.update(dict.fromkeys(funil.chaves(e.campos_obrigatorios)))
    if not exigidos:
        return
    falta = campos_op.faltando(o, exigidos)
    if falta:
        raise NegocioException(422, f'Para avançar para "{nova.nome}", preencha: {", ".join(falta)}.')


def _exigir_aberta(o: Oportunidade) -> None:
    if o.status != Status.ABERTA:
        raise conflito("Esta oportunidade está fechada. Reabra para mudar.")


def registrar(o: Oportunidade, texto_: str) -> None:
    """Linha no histórico da oportunidade (também usado pela proposta)."""
    db().add(HistoricoOportunidade(oportunidade=o, usuario=refs.eu_usuario(), texto=texto_))


# ---------------------------------------------------------------- gravação


def _preencher_comercial(o: Oportunidade, r: OportunidadeReq) -> None:
    """Campos da tabela padrão (iguais aos que o Nexo puxa). O código externo é único por empresa."""
    codigo = texto(r.codigo_externo)
    if codigo is not None and codigo != o.codigo_externo:
        outra = consultas.por_codigo_externo(codigo)
        if outra is not None and outra.id != o.id:
            raise conflito(f'Já existe uma oportunidade com o código "{codigo}".')
    o.codigo_externo = codigo
    o.produto = texto(r.produto)
    o.tipo = texto(r.tipo)
    o.mensalidade = r.mensalidade
    o.instalacao = r.instalacao


def _vincular(o: Oportunidade, organizacao_id: int | None, contato_id: int | None) -> None:
    org = refs.organizacao(organizacao_id)
    contato = refs.contato(contato_id)
    # Sem organização escolhida, herda a do contato.
    if org is None and contato is not None:
        org = contato.organizacao
    o.organizacao = org
    o.contato = contato


def criar(r: OportunidadeReq) -> dict:
    if r.etapa_id is not None:
        etapa = refs.etapa(r.etapa_id)
    else:
        em_ordem = _etapas_em_ordem()
        if not em_ordem:
            raise invalido("Configure o funil antes.")
        etapa = em_ordem[0]
    o = Oportunidade(titulo=r.titulo.strip(), etapa=etapa, responsavel=refs.responsavel(r.responsavel_id))
    o.valor = Decimal("0") if r.valor is None else r.valor
    _vincular(o, r.organizacao_id, r.contato_id)
    o.previsao_fechamento = r.previsao_fechamento
    o.origem = texto(r.origem)
    _preencher_comercial(o, r)
    o.extras = campos_personalizados.aplicar(CampoPersonalizadoEntidade.OPORTUNIDADE, None, r.extras)
    db().add(o)
    db().flush()
    _automacao("ao_entrar_etapa", o)
    apos_editar(o, set())
    registrar(o, f'Criou a oportunidade em "{etapa.nome}"' + (f", valor {reais(o.valor)}" if o.valor > 0 else "") + ".")
    inspecao.registrar(o, EventoOportunidadeTipo.CRIADA, None, etapa.nome, None, o.valor)
    _evento("oportunidade.criada", o)
    return dto(o)


def atualizar(id_: int, r: OportunidadeReq) -> dict:
    o = buscar(id_)
    mudancas: list[str] = []
    preenchidos_antes = campos_op.preenchidos(o)
    foto_antes = _foto(o)
    etapa_antes = o.etapa

    titulo = r.titulo.strip()
    if titulo != o.titulo:
        mudancas.append(f'título para "{titulo}"')
        o.titulo = titulo

    valor = Decimal("0") if r.valor is None else r.valor
    if valor != o.valor:
        mudancas.append(f"valor de {reais(o.valor)} para {reais(valor)}")
        inspecao.valor(o, o.valor, valor)
        o.valor = valor
    # A troca de etapa vai para o fim: os campos obrigatórios valem já com o que foi preenchido nesta edição.
    nova_etapa = refs.etapa(r.etapa_id) if r.etapa_id is not None and r.etapa_id != o.etapa.id else None
    if ve_tudo() and r.responsavel_id is not None and r.responsavel_id != o.responsavel.id:
        novo = refs.responsavel(r.responsavel_id)
        mudancas.append(f"responsável de {o.responsavel.nome} para {novo.nome}")
        o.responsavel = novo
    if r.previsao_fechamento != o.previsao_fechamento:
        mudancas.append("previsão de fechamento para "
                        + ("(sem data)" if r.previsao_fechamento is None else r.previsao_fechamento.strftime("%d/%m/%Y")))
        if o.status == Status.ABERTA:
            inspecao.previsao(o, o.previsao_fechamento, r.previsao_fechamento)
        o.previsao_fechamento = r.previsao_fechamento
    org_antes = None if o.organizacao is None else o.organizacao.id
    contato_antes = None if o.contato is None else o.contato.id
    _vincular(o, r.organizacao_id, r.contato_id)
    org_depois = None if o.organizacao is None else o.organizacao.id
    if org_antes != org_depois:
        mudancas.append("empresa para " + ("(nenhuma)" if o.organizacao is None else o.organizacao.nome))
    if contato_antes != r.contato_id:
        mudancas.append("contato para " + ("(nenhum)" if o.contato is None else o.contato.nome))
    o.origem = texto(r.origem)
    produto_antes = o.produto
    _preencher_comercial(o, r)
    o.extras = campos_personalizados.aplicar(CampoPersonalizadoEntidade.OPORTUNIDADE, o.extras, r.extras)
    if produto_antes != o.produto:
        mudancas.append("produto para " + ("(nenhum)" if o.produto is None else o.produto))

    if nova_etapa is not None:
        if o.status == Status.ABERTA:
            _exigir_campos_para_entrar(o, nova_etapa)
        mudancas.append(f'etapa de "{o.etapa.nome}" para "{nova_etapa.nome}"')
        inspecao.etapa(o, o.etapa, nova_etapa)
        o.etapa = nova_etapa

    if mudancas:
        registrar(o, "Alterou " + "; ".join(mudancas) + ".")
    if nova_etapa is not None:
        _automacao("ao_entrar_etapa", o)
    apos_editar(o, preenchidos_antes)
    if nova_etapa is not None:
        _evento("oportunidade.etapa_mudou", o, etapaAnteriorId=etapa_antes.id, etapaAnterior=etapa_antes.nome)
    if _foto(o) != foto_antes:
        _evento("oportunidade.atualizada", o)
    return dto(o)


def mover(id_: int, etapa_id: int | None) -> dict:
    o = buscar(id_)
    _exigir_aberta(o)
    nova = refs.etapa(etapa_id)
    if nova.id != o.etapa.id:
        anterior = o.etapa
        _exigir_campos_para_entrar(o, nova)
        registrar(o, f'Moveu de "{o.etapa.nome}" para "{nova.nome}".')
        inspecao.etapa(o, o.etapa, nova)
        o.etapa = nova
        _automacao("ao_entrar_etapa", o)
        _evento("oportunidade.etapa_mudou", o, etapaAnteriorId=anterior.id, etapaAnterior=anterior.nome)
    return dto(o)


def categoria(id_: int, categoria_: OportunidadeCategoria | None) -> dict:
    """Categoria da previsão de vendas (dono da oportunidade ou gestão)."""
    o = buscar(id_)
    _exigir_aberta(o)
    if categoria_ is None:
        raise invalido("Escolha a categoria.")
    if categoria_ != o.categoria:
        registrar(o, f'Mudou a previsão para "{nome_categoria(categoria_)}".')
        o.categoria = categoria_
        _evento("oportunidade.atualizada", o, categoria=categoria_)
    return dto(o)


def ganhar(id_: int) -> dict:
    o = buscar(id_)
    _exigir_aberta(o)
    # Desconto acima do limite só vale depois de aprovado: sem isso, fechar a venda contornava a alçada.
    if o.aprovacao_status == OportunidadeAprovacao.PENDENTE:
        raise conflito("Falta a aprovação do desconto"
                       + ("" if o.aprovacao_desconto is None else f" de {_pct(o.aprovacao_desconto)}")
                       + ": a venda só pode ser marcada como ganha depois que o gestor aprovar.")
    if o.aprovacao_status == OportunidadeAprovacao.RECUSADA:
        raise conflito("O desconto desta proposta foi recusado"
                       + ("" if o.aprovacao_obs is None else f" ({o.aprovacao_obs})")
                       + ". Ajuste os itens da proposta antes de marcar a venda como ganha.")
    o.status = Status.GANHA
    o.fechada_em = agora()
    o.motivo_perda = None
    registrar(o, f"Marcou como GANHA ({reais(o.valor)}).")
    inspecao.registrar(o, EventoOportunidadeTipo.GANHA, o.etapa.nome, None, None, o.valor)
    # Venda ganha faz a empresa virar "Cliente ativo" no cadastro.
    marcar = _de_outro_modulo("organizacao", "marcar_como_cliente")
    if marcar is not None:
        marcar(o.organizacao)
    _automacao("ao_ganhar", o)
    _evento("oportunidade.ganha", o, fechadaEm=o.fechada_em)
    return dto(o)


def perder(id_: int, motivo: str | None, detalhe_: str | None) -> dict:
    """Motivo: um da lista da empresa (Configurações › Motivos de perda). Sem lista cadastrada, vale
    texto livre. O detalhe é opcional e livre."""
    return _perder(id_, motivo, detalhe_, True)


def perder_importada(id_: int, motivo: str | None) -> dict:
    """Integração: o motivo vem do outro CRM e é gravado como veio, sem exigir a lista."""
    return _perder(id_, motivo, None, False)


def _perder(id_: int, motivo: str | None, detalhe_: str | None, da_lista: bool) -> dict:
    o = buscar(id_)
    _exigir_aberta(o)
    m = texto(motivo)
    if m is None:
        raise invalido("Diga o motivo da perda.")
    lista = motivos_perda.nomes_ativos() if da_lista else []
    if lista:
        m = next((x for x in lista if x.lower() == m.lower()), None)
        if m is None:
            raise invalido("Escolha um motivo da lista.")
    m = m[:200]
    d = texto(detalhe_)
    if d is not None:
        d = d[:500]
    o.status = Status.PERDIDA
    o.fechada_em = agora()
    o.motivo_perda = m
    o.detalhe_perda = d
    registrar(o, f"Marcou como PERDIDA. Motivo: {m}" + ("" if d is None else f" — {d}"))
    inspecao.registrar(o, EventoOportunidadeTipo.PERDIDA, o.etapa.nome, m, None, o.valor)
    _evento("oportunidade.perdida", o, motivoPerda=m, detalhePerda=d, fechadaEm=o.fechada_em)
    return dto(o)


def reabrir(id_: int) -> dict:
    o = buscar(id_)
    if o.status == Status.ABERTA:
        return dto(o)
    antes = "ganha" if o.status == Status.GANHA else "perdida"
    o.status = Status.ABERTA
    o.fechada_em = None
    o.motivo_perda = None
    o.detalhe_perda = None
    registrar(o, f"Reabriu a oportunidade (estava {antes}).")
    inspecao.registrar(o, EventoOportunidadeTipo.REABERTA, antes, o.etapa.nome, None, o.valor)
    _evento("oportunidade.reaberta", o, estava=antes)
    return dto(o)


def excluir(id_: int) -> None:
    exigir_gestao()
    o = buscar(id_)
    anotar("EXCLUSAO", f"Oportunidade #{o.id} {o.titulo}")
    dados = {"id": o.id, "titulo": o.titulo, "codigoExterno": o.codigo_externo, "responsavelId": o.responsavel_id}
    s = db()
    s.flush()
    s.execute(update(Atividade).where(Atividade.oportunidade_id == id_).values(oportunidade_id=None)
              .execution_options(synchronize_session=False))
    s.execute(delete(HistoricoOportunidade).where(HistoricoOportunidade.oportunidade_id == id_)
              .execution_options(synchronize_session=False))
    s.execute(delete(ItemOportunidade).where(ItemOportunidade.oportunidade_id == id_)
              .execution_options(synchronize_session=False))
    s.execute(delete(Anexo).where(Anexo.oportunidade_id == id_).execution_options(synchronize_session=False))
    # Lead que tinha gerado esta oportunidade volta a ser só "qualificado".
    for lead in s.execute(select(Lead).where(Lead.oportunidade_id == id_)).scalars():
        lead.oportunidade_id = None
        lead.status = LeadStatus.QUALIFICADO
    s.flush()
    s.execute(delete(EventoOportunidade).where(EventoOportunidade.oportunidade_id == id_)
              .execution_options(synchronize_session=False))
    s.delete(o)
    s.flush()
    publicar("oportunidade.excluida", dados, responsavel_id=dados["responsavelId"])
