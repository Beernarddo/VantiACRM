"""Porta de entrada única dos dados de fora (API de integração e planilha): cria ou atualiza leads
e oportunidades pelo código externo. Cada item roda no próprio ponto de retorno (savepoint), então
um item com erro não desfaz os outros. Tudo passa pelos serviços normais (mesmas regras, mesmo
isolamento por empresa, mesmo histórico, mesmos eventos).
"""
from __future__ import annotations

import datetime as dt
import logging
from typing import Callable

from pydantic import ConfigDict
from pydantic.alias_generators import to_camel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from vantia.modelos import Contato, Etapa, Lead, LeadStatus, Oportunidade, OportunidadeStatus, Organizacao, Usuario
from vantia.modulos.integracao import texto
from vantia.modulos.integracao.texto import limpo
from vantia.nucleo.acesso import eu, exigir_ver
from vantia.nucleo.comum import Req, buscar, hoje, normalizar_email
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import publicar

log = logging.getLogger("vantia.integracao")

MAXIMO = 5000
# Teto do funil quando a importação cria as etapas que faltam (criarEtapas).
MAXIMO_ETAPAS = 20

CRIADO, ATUALIZADO, ERRO = "CRIADO", "ATUALIZADO", "ERRO"


class _Entrada(Req):
    """Tudo texto: aceita número e data como vierem (planilha BR ou JSON)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore", coerce_numbers_to_str=True)


class LeadEntrada(_Entrada):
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
    responsavel: str | None = None


class OportunidadeEntrada(_Entrada):
    codigo_externo: str | None = None
    titulo: str | None = None
    empresa: str | None = None
    cnpj: str | None = None
    contato: str | None = None
    telefone: str | None = None
    email: str | None = None
    produto: str | None = None
    tipo: str | None = None
    etapa: str | None = None
    status: str | None = None
    motivo_perda: str | None = None
    mensalidade: str | None = None
    instalacao: str | None = None
    valor: str | None = None
    previsao_fechamento: str | None = None
    # Quando a venda foi ganha ou perdida no outro sistema (só vale com status Ganha/Perdida).
    data_fechamento: str | None = None
    origem: str | None = None
    responsavel: str | None = None


def _resultado(itens: list[dict], ignoradas: list[str]) -> dict:
    conta = {CRIADO: 0, ATUALIZADO: 0, ERRO: 0}
    for i in itens:
        conta[i["acao"]] += 1
    return {"recebidos": len(itens), "criados": conta[CRIADO], "atualizados": conta[ATUALIZADO], "erros": conta[ERRO],
            "itens": itens, "colunasIgnoradas": ignoradas}


# ---------------------------------------------------------------- leads


def leads(entrada: list[LeadEntrada | None] | None, ignoradas: list[str], primeira_linha: int) -> dict:
    _exigir_tamanho(entrada)
    itens = [_executar(primeira_linha + i, None if e is None else e.codigo_externo, lambda e=e: _gravar_lead(e))
             for i, e in enumerate(entrada)]
    return _resultado(itens, ignoradas)


def _gravar_lead(e: LeadEntrada | None) -> tuple[int, str]:
    from vantia.modulos.lead import servico as lead_servico

    if e is None:
        raise invalido("Item vazio.")
    codigo = limpo(e.codigo_externo)
    existente = None if codigo is None else db().execute(select(Lead).where(Lead.codigo_externo == codigo)).scalars().first()
    status = _status_lead(e.status)
    campos = {
        "codigo_externo": codigo, "razao_social": limpo(e.razao_social), "cnpj": limpo(e.cnpj),
        "contato_nome": limpo(e.contato_nome), "telefone": limpo(e.telefone), "email": limpo(e.email),
        "interesse": limpo(e.interesse), "status": None if status is None else status.name, "campanha": limpo(e.campanha),
        "origem": limpo(e.origem), "observacoes": limpo(e.observacoes),
    }
    # Responsável: "sem responsavel" = fila (vai `responsavel_id=None` DE PROPÓSITO no LeadReq);
    # vazio = não manda o campo (quem envia ou o rodízio; na atualização, mantém o atual).
    if _lead_sem_responsavel(e.responsavel):
        campos["responsavel_id"] = None
    else:
        responsavel_id = _responsavel(e.responsavel)
        if responsavel_id is not None:
            campos["responsavel_id"] = responsavel_id
    if existente is not None:
        # Lead de outro vendedor responde como inexistente (não dá para sobrescrever pela planilha).
        exigir_ver(existente.responsavel_id, "Lead")
        # Na atualização, campo que não veio mantém o valor atual.
        for k in ("razao_social", "cnpj", "contato_nome", "telefone", "email", "interesse", "campanha", "origem", "observacoes"):
            if campos[k] is None:
                campos[k] = getattr(existente, k)
        req = lead_servico.LeadReq(**campos)
        lead_servico.validar(req)
        return lead_servico.atualizar(existente.id, req)["id"], ATUALIZADO
    req = lead_servico.LeadReq(**campos)
    lead_servico.validar(req)
    return lead_servico.criar(req)["id"], CRIADO


def _lead_sem_responsavel(quem: str | None) -> bool:
    """O campo `responsavel` do lead pede a fila? Aceita "sem responsavel" (com ou sem acento),
    "nenhum" e "-". Só a gestão deixa lead sem responsável (vendedor não vê a fila)."""
    from vantia.nucleo.acesso import ve_tudo

    q = limpo(quem)
    if q is None or (q != "-" and texto.chave(q) not in ("semresponsavel", "nenhum")):
        return False
    if not ve_tudo():
        raise invalido("Só administrador ou gestor pode importar lead sem responsável.")
    return True


def _status_lead(s: str | None) -> LeadStatus | None:
    k = texto.chave(s)
    if not k:
        return None
    if k in ("novo", "new", "aberto"):
        return LeadStatus.NOVO
    if k in ("emcontato", "contatado", "contato", "emandamento", "trabalhando"):
        return LeadStatus.EM_CONTATO
    if k in ("qualificado", "qualified"):
        return LeadStatus.QUALIFICADO
    if k in ("descartado", "perdido", "desqualificado", "seminteresse"):
        return LeadStatus.DESCARTADO
    if k == "convertido":
        raise invalido('Status "Convertido" não se importa: use "Gerar oportunidade" no CRM.')
    raise invalido(f"Status de lead desconhecido: {s}")


# ---------------------------------------------------------------- oportunidades


def oportunidades(entrada: list[OportunidadeEntrada | None] | None, ignoradas: list[str], primeira_linha: int,
                  criar_etapas: bool = False) -> dict:
    """criar_etapas: a etapa que não existir no funil é criada no fim dele (até MAXIMO_ETAPAS)."""
    _exigir_tamanho(entrada)
    itens = [_executar(primeira_linha + i, None if e is None else e.codigo_externo,
                       lambda e=e: _gravar_oportunidade(e, criar_etapas))
             for i, e in enumerate(entrada)]
    return _resultado(itens, ignoradas)


def _gravar_oportunidade(e: OportunidadeEntrada | None, criar_etapas: bool = False) -> tuple[int, str]:
    from vantia.modulos.oportunidade import servico as op_servico

    if e is None:
        raise invalido("Item vazio.")
    codigo = limpo(e.codigo_externo)
    atual = None if codigo is None else db().execute(
        select(Oportunidade).where(Oportunidade.codigo_externo == codigo)).scalars().first()
    if atual is not None:
        exigir_ver(atual.responsavel_id, "Oportunidade")

    org = _organizacao(e.empresa, e.cnpj, e.telefone, e.email)
    contato = _contato(e.contato, org, e.telefone, e.email)
    produto = limpo(e.produto)
    titulo = limpo(e.titulo)
    if titulo is None and atual is None:
        nome_empresa = org.nome if org is not None else None
        titulo = f"{produto} - {nome_empresa}" if produto is not None and nome_empresa is not None else (produto or nome_empresa)
        if titulo is None:
            raise invalido("Informe o título, a empresa ou o produto.")
        titulo = titulo[:160]
    fechamento = _data_fechamento(e.data_fechamento)
    etapa_id = _etapa(e.etapa, criar_etapas)

    def ou(novo, campo: str):
        """Na atualização, campo que não veio mantém o valor atual."""
        return novo if novo is not None or atual is None else getattr(atual, campo)

    campos = {
        "titulo": ou(titulo, "titulo"),
        "valor": ou(texto.numero(e.valor, "valor"), "valor"),
        "etapa_id": etapa_id,
        "organizacao_id": org.id if org is not None else ou(None, "organizacao_id"),
        "contato_id": contato.id if contato is not None else ou(None, "contato_id"),
        "responsavel_id": _responsavel(e.responsavel),
        "previsao_fechamento": ou(texto.data(e.previsao_fechamento, "previsaoFechamento"), "previsao_fechamento"),
        "origem": ou(limpo(e.origem), "origem"),
        "codigo_externo": codigo,
        "produto": ou(produto, "produto"),
        "tipo": ou(limpo(e.tipo), "tipo"),
        "mensalidade": ou(texto.numero(e.mensalidade, "mensalidade"), "mensalidade"),
        "instalacao": ou(texto.numero(e.instalacao, "instalacao"), "instalacao"),
    }
    req = op_servico.OportunidadeReq(**campos)
    op_servico.validar(req)

    status_antes, fechada_antes = (None, None) if atual is None else (atual.status, atual.fechada_em)
    if atual is not None:
        id_ = atual.id
        if atual.status != OportunidadeStatus.ABERTA and etapa_id is not None:
            op_servico.reabrir(id_)
        op_servico.atualizar(id_, req)
        acao = ATUALIZADO
    else:
        id_ = op_servico.criar(req)["id"]
        acao = CRIADO
    _aplicar_status(id_, e.status, e.motivo_perda)
    _acertar_fechamento(id_, fechamento, status_antes, fechada_antes)
    return id_, acao


def _data_fechamento(s: str | None) -> dt.date | None:
    d = texto.data(s, "dataFechamento")
    if d is not None and d > hoje():
        raise invalido(f"A data de fechamento não pode ser no futuro: {limpo(s)}")
    return d


def _acertar_fechamento(id_: int, fechamento: dt.date | None, status_antes: OportunidadeStatus | None,
                        fechada_antes: dt.datetime | None) -> None:
    """Ganhar/perder gravam "fechada em" = agora. Aqui a data volta a ser a do outro sistema
    (`dataFechamento`); sem ela, o reenvio de uma oportunidade que já estava fechada no mesmo status
    mantém a data que tinha. Venda ganha com data também puxa o "cliente desde" da empresa para trás."""
    from vantia.modulos.oportunidade import servico as op_servico
    from vantia.modulos.organizacao import servico as org_servico

    o = buscar(Oportunidade, id_, "Oportunidade")
    if o.status == OportunidadeStatus.ABERTA:
        return
    mesma = status_antes == o.status and fechada_antes is not None
    if mesma and (fechamento is None or fechada_antes.date() == fechamento):
        o.fechada_em = fechada_antes
    elif fechamento is not None and (o.fechada_em is None or o.fechada_em.date() != fechamento):
        # Meio-dia: não muda de dia por causa de fuso em nenhuma tela ou relatório.
        o.fechada_em = dt.datetime.combine(fechamento, dt.time(12, 0))
        op_servico.registrar(o, f"Data de fechamento acertada para {fechamento:%d/%m/%Y} (importação).")
    if o.status == OportunidadeStatus.GANHA:
        org_servico.antecipar_cliente_desde(o.organizacao, fechamento)


def _aplicar_status(id_: int, status: str | None, motivo: str | None) -> None:
    from vantia.modulos.oportunidade import servico as op_servico

    k = texto.chave(status)
    if not k:
        return
    if k in ("aberta", "aberto", "emandamento", "andamento", "open"):
        alvo = OportunidadeStatus.ABERTA
    elif k in ("ganha", "ganho", "won", "fechada", "fechado", "vendida", "contratoassinado"):
        alvo = OportunidadeStatus.GANHA
    elif k in ("perdida", "perdido", "lost", "declinou", "declinada", "cancelada"):
        alvo = OportunidadeStatus.PERDIDA
    else:
        raise invalido(f"Status de oportunidade desconhecido: {status} (use Aberta, Ganha ou Perdida)")
    agora_ = buscar(Oportunidade, id_, "Oportunidade").status
    if agora_ == alvo:
        return
    if agora_ != OportunidadeStatus.ABERTA:
        op_servico.reabrir(id_)
    if alvo == OportunidadeStatus.GANHA:
        op_servico.ganhar(id_)
    if alvo == OportunidadeStatus.PERDIDA:
        # O motivo vem do outro CRM e é gravado como veio, sem exigir a lista da empresa.
        op_servico.perder_importada(id_, limpo(motivo) or "Importada como perdida")


def _organizacao(nome: str | None, cnpj: str | None, telefone: str | None, email: str | None) -> Organizacao | None:
    """Acha a empresa pelo CNPJ, depois pelo nome; se não achar e tiver nome, cadastra."""
    doc = None if limpo(cnpj) is None else ("".join(c for c in cnpj if c.isascii() and c.isdigit()) or None)
    n = limpo(nome)
    if doc is not None:
        achada = db().execute(select(Organizacao).where(Organizacao.documento == doc).order_by(Organizacao.id)).scalars().first()
        if achada is not None:
            return achada
    if n is not None:
        achada = db().execute(
            select(Organizacao).where(func.lower(Organizacao.nome) == n.lower()).order_by(Organizacao.id)).scalars().first()
        if achada is not None:
            return achada
    if n is None and doc is None:
        return None
    if n is None:
        raise invalido(f"Empresa com CNPJ {doc} não está cadastrada: informe o nome da empresa.")
    o = Organizacao(nome=n[:160], documento=doc, telefone=limpo(telefone), email=limpo(email))
    db().add(o)
    db().flush()
    # Gravada direto pelo modelo (como no sistema anterior): o evento é publicado aqui.
    publicar("organizacao.criada", {"id": o.id, "nome": o.nome, "documento": o.documento, "situacao": o.situacao,
                                   "responsavelId": o.responsavel_id})
    return o


def _contato(nome: str | None, org: Organizacao | None, telefone: str | None, email: str | None) -> Contato | None:
    n = limpo(nome)
    if n is None:
        return None
    if org is not None:
        k = texto.chave(n)
        for c in db().execute(select(Contato).where(Contato.organizacao_id == org.id).order_by(func.lower(Contato.nome))).scalars():
            if texto.chave(c.nome) == k:
                return c
    c = Contato(nome=n[:120], organizacao=org, telefone=limpo(telefone), email=limpo(email))
    db().add(c)
    db().flush()
    publicar("contato.criado", {"id": c.id, "nome": c.nome, "email": c.email, "telefone": c.telefone, "celular": c.celular,
                               "organizacaoId": c.organizacao_id, "responsavelId": c.responsavel_id})
    return c


def _etapa(nome: str | None, criar: bool = False) -> int | None:
    k = texto.chave(nome)
    if not k:
        return None
    for e in db().execute(select(Etapa).order_by(Etapa.ordem, Etapa.id)).scalars():
        if texto.chave(e.nome) == k:
            return e.id
    if not criar:
        raise invalido(f'Etapa "{nome}" não existe no funil (Configurações > Conta e funil).')
    # A lista de etapas é do administrador (como na tela do funil); a chave de API age como ele.
    if not eu().is_admin:
        raise invalido(f'Etapa "{nome}" não existe no funil e só o administrador pode criar etapas.')
    from vantia.modulos.funil import servico as funil

    return funil.criar_no_fim(nome, MAXIMO_ETAPAS).id


def _responsavel(quem: str | None) -> int | None:
    """Responsável por e-mail ou pelo nome exato de um usuário ativo. Vazio = quem envia."""
    q = limpo(quem)
    if q is None:
        return None
    if "@" in q:
        u = db().execute(select(Usuario).where(Usuario.email == normalizar_email(q))).scalars().first()
        if u is None or not u.ativo:
            raise invalido(f"Responsável não encontrado: {q}")
        return u.id
    k = texto.chave(q)
    for u in db().execute(select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome)).scalars():
        if texto.chave(u.nome) == k:
            return u.id
    raise invalido(f"Responsável não encontrado: {q} (use o e-mail do usuário)")


# ---------------------------------------------------------------- comum


def _executar(linha: int, codigo: str | None, acao: Callable[[], tuple[int, str]]) -> dict:
    def item(id_: int | None, feito: str, erro: str | None) -> dict:
        return {"linha": linha, "codigoExterno": limpo(codigo), "id": id_, "acao": feito, "erro": erro}

    try:
        # Ponto de retorno por linha: o erro desfaz só o que esta linha gravou (inclusive a empresa
        # e o contato cadastrados por ela).
        with db().begin_nested():
            id_, feito = acao()
            db().flush()
        return item(id_, feito, None)
    except NegocioException as e:
        return item(None, ERRO, e.mensagem)
    except IntegrityError:
        return item(None, ERRO, "Dado repetido ou inválido para o banco.")
    except Exception:  # noqa: BLE001  uma linha estragada não derruba o envio
        log.exception("Erro inesperado no recebimento (linha %s)", linha)
        return item(None, ERRO, "Erro inesperado nesta linha.")


def _exigir_tamanho(entrada: list | None) -> None:
    if not entrada:
        raise invalido("Nenhum registro recebido.")
    if len(entrada) > MAXIMO:
        raise invalido(f"Máximo de {MAXIMO} registros por envio.")
