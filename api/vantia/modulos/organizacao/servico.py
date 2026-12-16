"""Cliente (empresa para quem a equipe vende): cadastro, pós-venda e ficha.

Quem VÊ e quem MEXE (decisão de 07/12/2026, depois da auditoria de segurança):
- o cadastro é base comum: todo mundo da empresa vê a ficha (para não prospectar quem já é cliente);
- só MEXE no cliente (cadastro, contatos, pós-venda, relacionamento, contratos, faturamento) quem
  cuida dele: o responsável, a gestão dele (administrador, gestor sem time, ou gestor do time do
  responsável) e qualquer pessoa enquanto o cliente não tem responsável. A regra é uma só e fica em
  organizacao/permissao.py (`pode_editar`).
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import joinedload

from vantia.modelos import (
    Anexo,
    Atividade,
    CampoPersonalizadoEntidade,
    Contato,
    Contrato,
    Lead,
    Oportunidade,
    OportunidadeStatus,
    Organizacao,
    OrganizacaoAlteracao,
    OrganizacaoSituacao,
    Relacionamento,
)
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum import referencias as refs
from vantia.modulos.comum.extras import extras_ler
from vantia.modulos.contato import servico as contatos
from vantia.modulos.organizacao import permissao, vinculos
from vantia.modulos.organizacao.permissao import exigir_editar, pode_editar  # noqa: F401  (a regra é uma só)
from vantia.modulos.relacionamento import opcoes
from vantia.nucleo.acesso import Escopo, eu, exigir_gestao, ve_tudo
from vantia.nucleo.comum import Req, email_valido, exigir, hoje, like, max_tam, paginar, ref, texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.eventos import publicar

Situacao = OrganizacaoSituacao
# Campos do cadastro que entram em "quem mudou o quê" (nome na API -> atributo).
_CAMPOS_DO_CADASTRO = {"nome": "nome", "nomeFantasia": "nome_fantasia", "documento": "documento", "segmento": "segmento",
                       "telefone": "telefone", "email": "email", "site": "site", "endereco": "endereco",
                       "cidade": "cidade", "uf": "uf", "observacoes": "observacoes"}


class OrganizacaoReq(Req):
    nome: str | None = None
    nome_fantasia: str | None = None
    documento: str | None = None
    situacao: str | None = None
    segmento: str | None = None
    telefone: str | None = None
    email: str | None = None
    site: str | None = None
    endereco: str | None = None
    cidade: str | None = None
    uf: str | None = None
    observacoes: str | None = None
    responsavel_id: int | None = None
    extras: dict | None = None
    # Opcional e só para a gestão: sem ele, a data continua sendo a do dia em que virou cliente.
    cliente_desde: dt.date | None = None


class PosVendaReq(Req):
    farol: str | None = None
    periodicidade: str | None = None
    status_pos_venda: str | None = None
    potencial: Decimal | None = None
    share: Decimal | None = None
    quantidade_pa: int | None = None
    comentario: str | None = None


@dataclass(frozen=True)
class Filtro:
    """Filtros da lista de clientes (como os do Pós Venda do Nexo). farol "SEM" = sem farol."""

    q: str | None = None
    responsavel_id: int | None = None
    situacao: str | None = None
    farol: str | None = None
    sem_contato30: bool = False
    fora_da_periodicidade: bool = False
    sem_responsavel: bool = False
    nunca_contatado: bool = False


def _situacao(valor: str | None) -> OrganizacaoSituacao | None:
    """Situação desconhecida no corpo é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return Situacao[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


def cabe_em_digitos(valor: Decimal, inteiros: int, fracao: int) -> bool:
    """O @Digits do Java: no máximo `inteiros` dígitos antes da vírgula e `fracao` depois."""
    t = valor.as_tuple()
    if not isinstance(t.exponent, int):  # NaN / infinito
        return False
    return max(0, len(t.digits) + t.exponent) <= inteiros and max(0, -t.exponent) <= fracao


def validar(r: OrganizacaoReq) -> None:
    """As conferências de formato que a tela espera (o @Valid do Java)."""
    _situacao(r.situacao)
    exigir(r.nome, "Informe a razão social.")
    max_tam(r.nome, 160, "Razão social muito longa.")
    max_tam(r.nome_fantasia, 160, "Nome fantasia muito longo.")
    max_tam(r.documento, 20, "CNPJ inválido.")
    max_tam(r.segmento, 80, "Segmento muito longo.")
    max_tam(r.telefone, 30, "Telefone muito longo.")
    email_valido(r.email)
    max_tam(r.email, 160, "E-mail muito longo.")
    max_tam(r.site, 160, "Site muito longo.")
    max_tam(r.endereco, 300, "Endereço muito longo.")
    max_tam(r.cidade, 80, "Cidade muito longa.")
    max_tam(r.uf, 2, "Use a sigla do estado (ex.: SP).")
    max_tam(r.observacoes, 2000, "Observações muito longas.")
    if r.cliente_desde is not None and r.cliente_desde > hoje():
        raise invalido('"Cliente desde" não pode ser uma data no futuro.')


def validar_pos_venda(r: PosVendaReq) -> None:
    if r.potencial is not None and (r.potencial < 0 or not cabe_em_digitos(r.potencial, 13, 2)):
        raise invalido("Potencial inválido.")
    if r.share is not None and not (0 <= r.share <= 100):
        raise invalido("Share vai de 0 a 100.")
    if r.quantidade_pa is not None and r.quantidade_pa < 0:
        raise invalido("Quantidade inválida.")
    max_tam(r.comentario, 3000, "Comentário muito longo.")


def fora_da_periodicidade(o: Organizacao) -> bool:
    dias = None if o.periodicidade is None else opcoes.PERIODICIDADES.get(o.periodicidade)
    if dias is None:
        return False
    return o.ultimo_contato is None or o.ultimo_contato < hoje() - dt.timedelta(days=dias)


def dto(o: Organizacao) -> dict:
    return {"id": o.id, "nome": o.nome, "nomeFantasia": o.nome_fantasia, "documento": o.documento, "situacao": o.situacao,
            "segmento": o.segmento, "telefone": o.telefone, "email": o.email, "site": o.site, "endereco": o.endereco,
            "cidade": o.cidade, "uf": o.uf, "observacoes": o.observacoes, "responsavel": ref(o.responsavel),
            "clienteDesde": o.cliente_desde, "farol": o.farol, "periodicidade": o.periodicidade,
            "statusPosVenda": o.status_pos_venda, "potencial": o.potencial, "share": o.share_pct,
            "quantidadePa": o.quantidade_pa, "comentarioPosVenda": o.comentario_pos_venda,
            "ultimoContato": o.ultimo_contato, "foraDaPeriodicidade": fora_da_periodicidade(o),
            "criadoEm": o.criado_em, "atualizadoEm": o.atualizado_em, "extras": extras_ler(o.extras)}


def _evento(tipo: str, o: Organizacao) -> None:
    # Cliente é base comum da empresa: o tempo real entrega organizacao.* a todos (tempo_real.BASE_COMUM),
    # por isso o evento só leva o que qualquer pessoa da empresa já vê na lista de clientes.
    publicar(tipo, {"id": o.id, "nome": o.nome, "documento": o.documento, "situacao": o.situacao,
                    "responsavelId": o.responsavel_id}, responsavel_id=o.responsavel_id)


def _atualizada(o: Organizacao) -> None:
    db().flush()  # o id do responsável só acompanha a troca depois de gravar
    _evento("organizacao.atualizada", o)


def _buscar(id_: int | None) -> Organizacao:
    o = db().get(Organizacao, id_) if id_ is not None else None
    if o is None:
        raise NegocioException(404, "Cliente não encontrado.")
    return o


# ---------------------------------------------------------------- consultas usadas também por outros módulos


def por_nome(nome_minusculo: str) -> list[Organizacao]:
    return list(db().execute(select(Organizacao).where(func.lower(Organizacao.nome) == nome_minusculo)
                             .order_by(Organizacao.id)).scalars())


def por_documento(documento: str) -> list[Organizacao]:
    return list(db().execute(select(Organizacao).where(Organizacao.documento == documento)
                             .order_by(Organizacao.id)).scalars())


def filiais(matriz_id: int) -> list[Organizacao]:
    return list(db().execute(select(Organizacao).where(Organizacao.matriz_id == matriz_id)
                             .order_by(func.lower(Organizacao.nome))).scalars())


# ---------------------------------------------------------------- lista


def _consulta(f: Filtro):
    termo = like(f.q)
    digitos = re.sub(r"\D", "", f.q or "")
    p = []
    if f.responsavel_id is not None:
        p.append(Organizacao.responsavel_id == f.responsavel_id)
    if f.sem_responsavel:
        p.append(Organizacao.responsavel_id.is_(None))
    if f.nunca_contatado:
        p.append(Organizacao.ultimo_contato.is_(None))
    if texto(f.situacao) is not None:
        try:
            p.append(Organizacao.situacao == Situacao[f.situacao.upper()])
        except KeyError:
            raise invalido("Situação inválida.") from None
    if f.farol is not None and f.farol.upper() == "SEM":
        p.append(Organizacao.farol.is_(None))
    elif texto(f.farol) is not None:
        p.append(Organizacao.farol == f.farol)
    dia = hoje()
    if f.sem_contato30:
        p.append(or_(Organizacao.ultimo_contato.is_(None), Organizacao.ultimo_contato < dia - dt.timedelta(days=30)))
    if f.fora_da_periodicidade:
        p.append(or_(*[and_(Organizacao.periodicidade == nome,
                            or_(Organizacao.ultimo_contato.is_(None),
                                Organizacao.ultimo_contato < dia - dt.timedelta(days=dias)))
                       for nome, dias in opcoes.PERIODICIDADES.items()]))
    if termo != "%":
        ou = [func.lower(Organizacao.nome).like(termo),
              func.lower(func.coalesce(Organizacao.nome_fantasia, "")).like(termo),
              func.lower(func.coalesce(Organizacao.cidade, "")).like(termo)]
        if len(digitos) >= 3:
            ou.append(func.coalesce(Organizacao.documento, "").like(f"%{digitos}%"))
            ou.append(func.coalesce(Organizacao.busca_telefones, "").like(f"%{digitos}%"))
        p.append(or_(*ou))
    return (select(Organizacao).options(joinedload(Organizacao.responsavel)).where(*p)
            .order_by(func.lower(Organizacao.nome)))


def pesquisar(f: Filtro, pagina: int | None) -> dict:
    from vantia.modulos.contrato import servico as contratos  # importa aqui: o módulo de contratos usa este

    p = paginar(_consulta(f), pagina, dto)
    contratos.resumir_na_carteira(p["itens"])  # contratosAtivos e valorMensalContratos de cada cliente da página
    from vantia.modulos.faturamento import servico as faturamentos  # idem: o módulo de faturamento usa este

    faturamentos.resumir_na_carteira(p["itens"])  # faturamentoUltimoMes, faturamentoMesAnterior e a variação
    return p


def resumo(f: Filtro) -> dict:
    todas = db().execute(_consulta(Filtro(f.q, f.responsavel_id, f.situacao))).scalars().all()
    por_farol = {x: 0 for x in opcoes.FAROIS}
    por_farol["SEM"] = 0
    por_situacao = {s.name: 0 for s in Situacao}
    sem30 = fora = 0
    corte30 = hoje() - dt.timedelta(days=30)
    for o in todas:
        por_farol[o.farol if o.farol in por_farol else "SEM"] += 1
        por_situacao[o.situacao.name] += 1
        if o.ultimo_contato is None or o.ultimo_contato < corte30:
            sem30 += 1
        if fora_da_periodicidade(o):
            fora += 1
    return {"total": len(todas), "porFarol": por_farol, "porSituacao": por_situacao, "semContato30": sem30,
            "foraDaPeriodicidade": fora}


# ---------------------------------------------------------------- ficha


def detalhe(id_: int) -> dict:
    o = _buscar(id_)
    meu_id = eu().id
    rels = db().execute(select(Relacionamento).options(joinedload(Relacionamento.usuario), joinedload(Relacionamento.contato))
                        .where(Relacionamento.organizacao_id == id_)
                        .order_by(Relacionamento.data.desc(), Relacionamento.id.desc())).scalars().all()
    alts = db().execute(select(OrganizacaoAlteracao).options(joinedload(OrganizacaoAlteracao.usuario))
                        .where(OrganizacaoAlteracao.organizacao_id == id_)
                        .order_by(OrganizacaoAlteracao.criado_em.desc(), OrganizacaoAlteracao.id.desc())).scalars().all()
    matriz = None if o.matriz_id is None else db().get(Organizacao, o.matriz_id)
    filhas = filiais(id_)
    return {
        "organizacao": dto(o),
        # A tela esconde os botões de quem só pode olhar (a API recusa de qualquer jeito).
        "podeEditar": pode_editar(o),
        "podeExcluir": ve_tudo() and pode_editar(o),
        "podeEditarPosVenda": pode_editar_pos_venda(o),
        "contatos": [contatos.dto(c) for c in contatos.da_organizacao(id_)],
        "relacionamentos": [{"id": r.id, "data": r.data, "tipo": r.tipo, "motivo": r.motivo, "descricao": r.descricao,
                             "contato": ref(r.contato), "autor": ref(r.usuario), "meu": r.usuario_id == meu_id,
                             "criadoEm": r.criado_em, "editadoEm": r.editado_em} for r in rels],
        # "Quem mudou o quê" só para a gestão: o vendedor que herdou o cliente não vê o nome nem as
        # mudanças de quem atendia antes (mesmo sigilo adotado no Nexo em 07/12/2026).
        "alteracoes": [{"campo": a.campo, "antes": a.antes, "depois": a.depois, "autor": ref(a.usuario),
                        "data": a.criado_em} for a in alts] if eu().papel in ("ADMIN", "GESTOR") else [],
        "oportunidades": vinculos.oportunidades(Oportunidade.organizacao_id == id_),
        "atividades": vinculos.atividades(Atividade.organizacao_id == id_),
        "matriz": ref(matriz),
        "filiais": [{"id": f.id, "nome": f.nome, "documento": f.documento, "cidade": f.cidade, "uf": f.uf,
                     "situacao": f.situacao} for f in filhas],
        "grupo": _grupo(o, filhas),
    }


def _grupo(o: Organizacao, filhas: list[Organizacao]) -> dict | None:
    """Totais da matriz + filiais (respeitando a carteira de quem vê). None se não houver filiais."""
    if not filhas:
        return None
    ids = [o.id] + [f.id for f in filhas]
    abertas = ganhas = 0
    v_aberto = v_ganho = Decimal(0)
    linhas = db().execute(select(Oportunidade.status, func.count(), func.coalesce(func.sum(Oportunidade.valor), 0))
                          .where(Oportunidade.organizacao_id.in_(ids), Escopo.visivel().filtrar(Oportunidade.responsavel_id))
                          .group_by(Oportunidade.status)).all()
    for status, n, valor in linhas:
        if status == OportunidadeStatus.ABERTA:
            abertas, v_aberto = n, valor
        if status == OportunidadeStatus.GANHA:
            ganhas, v_ganho = n, valor
    return {"empresas": len(ids), "abertas": abertas, "valorAberto": v_aberto, "ganhas": ganhas, "valorGanho": v_ganho}


# ---------------------------------------------------------------- cadastro


def criar(r: OrganizacaoReq) -> dict:
    _exigir_cnpj_livre(r.documento, None)
    o = Organizacao(nome=r.nome.strip())
    _preencher(o, r)
    o.extras = campos.aplicar(CampoPersonalizadoEntidade.CLIENTE, None, r.extras)
    o.responsavel = refs.responsavel(r.responsavel_id)
    db().add(o)
    db().flush()
    _evento("organizacao.criada", o)
    return dto(o)


def atualizar(id_: int, r: OrganizacaoReq) -> dict:
    o = _buscar(id_)
    exigir_editar(o)
    if r.informado("documento"):
        _exigir_cnpj_livre(r.documento, id_)
    antes = o.situacao
    cadastro_antes = {a: getattr(o, a) for a in _CAMPOS_DO_CADASTRO.values()}
    o.nome = r.nome.strip()
    _preencher(o, r)
    o.extras = campos.aplicar(CampoPersonalizadoEntidade.CLIENTE, o.extras, r.extras)
    if antes != o.situacao:
        _registrar_alteracao(o, "situacao", antes.name, o.situacao.name)
    # "Quem mudou o quê" também para os dados do cadastro (antes só situação e responsável ficavam).
    for campo, atributo in _CAMPOS_DO_CADASTRO.items():
        if cadastro_antes[atributo] != getattr(o, atributo):
            _registrar_alteracao(o, campo, _cortar(cadastro_antes[atributo]), _cortar(getattr(o, atributo)))
    if ve_tudo() and r.responsavel_id is not None and o.responsavel_id != r.responsavel_id:
        nome_antes = None if o.responsavel is None else o.responsavel.nome
        o.responsavel = refs.responsavel(r.responsavel_id)
        _registrar_alteracao(o, "responsavel", nome_antes, o.responsavel.nome)
    _atualizada(o)
    return dto(o)


def atualizar_pos_venda(id_: int, r: PosVendaReq) -> dict:
    """Pós-venda (farol, periodicidade, status...). Grava "quem mudou o quê" campo a campo."""
    o = _buscar(id_)
    if not pode_editar_pos_venda(o):
        raise NegocioException(403, "Só o responsável pelo cliente ou o gestor dele altera o pós-venda.")
    farol = _opcao(r.farol, opcoes.FAROIS, "Farol")
    periodicidade = _opcao(r.periodicidade, opcoes.PERIODICIDADES, "Periodicidade")
    status = _opcao(r.status_pos_venda, opcoes.MOTIVOS, "Status do pós-venda")
    mudou = [
        _mudar(o, "farol", "farol", farol),
        _mudar(o, "periodicidade", "periodicidade", periodicidade),
        _mudar(o, "statusPosVenda", "status_pos_venda", status),
        _mudar(o, "potencial", "potencial", r.potencial),
        _mudar(o, "share", "share_pct", r.share),
        _mudar(o, "quantidadePa", "quantidade_pa", r.quantidade_pa),
        _mudar(o, "comentario", "comentario_pos_venda", texto(r.comentario)),
    ]
    if any(mudou):
        _atualizada(o)
    return dto(o)


def excluir(id_: int) -> None:
    exigir_gestao()
    o = _buscar(id_)
    exigir_editar(o)  # gestor com time só exclui cliente do próprio time
    anotar("EXCLUSAO", f"Cliente #{o.id} {o.nome}")
    ligados = contatos.contar_da_organizacao(id_) + sum(
        db().execute(select(func.count()).select_from(m).where(m.organizacao_id == id_)).scalar_one()
        for m in (Oportunidade, Atividade, Relacionamento))
    if ligados > 0:
        raise conflito("Este cliente tem contatos, oportunidades, atividades ou relacionamento. "
                       "Para tirar da carteira, mude a situação para Inativo.")
    db().execute(delete(OrganizacaoAlteracao).where(OrganizacaoAlteracao.organizacao_id == id_))
    db().execute(delete(Anexo).where(Anexo.organizacao_id == id_))
    db().execute(update(Organizacao).where(Organizacao.matriz_id == id_).values(matriz_id=None)
                 .execution_options(synchronize_session=False))
    dados = {"id": o.id, "nome": o.nome, "documento": o.documento}
    db().delete(o)
    db().flush()
    publicar("organizacao.excluida", dados)


def marcar_como_cliente(o: Organizacao | None) -> None:
    """Venda ganha: o cliente vira ativo (e ganha a data "cliente desde")."""
    if o is None:
        return
    if o.situacao != Situacao.CLIENTE:
        _registrar_alteracao(o, "situacao", o.situacao.name, Situacao.CLIENTE.name)
        o.situacao = Situacao.CLIENTE
        if o.cliente_desde is None:
            o.cliente_desde = hoje()
        _atualizada(o)
    elif o.cliente_desde is None:
        o.cliente_desde = hoje()


def antecipar_cliente_desde(o: Organizacao | None, quando: dt.date | None) -> None:
    """Venda antiga importada com a data do fechamento: "cliente desde" fica com a menor data
    entre a atual e a da venda (nunca empurra para depois)."""
    if o is None or quando is None:
        return
    if o.cliente_desde is None or quando < o.cliente_desde:
        o.cliente_desde = quando


def pode_editar_pos_venda(o: Organizacao) -> bool:
    """Pós-venda, contratos e faturamento: a mesma regra do cadastro (quem não mexe também não vê os valores)."""
    return permissao.pode_editar(o)


def definir_matriz(id_: int, matriz_id: int | None) -> dict:
    """Define (ou tira, com None) a matriz desta empresa. Não pode ser ela mesma nem criar um ciclo."""
    o = _buscar(id_)
    exigir_editar(o)
    if matriz_id is None:
        if o.matriz_id is not None:
            _registrar_alteracao(o, "matriz", _nome_de(o.matriz_id), None)
            o.matriz_id = None
            _atualizada(o)
        return dto(o)
    if matriz_id == id_:
        raise invalido("A empresa não pode ser matriz dela mesma.")
    m = _buscar(matriz_id)
    atual = m.matriz_id
    for _ in range(20):
        if atual is None:
            break
        if atual == id_:
            raise invalido(f'"{m.nome}" já é filial desta empresa.')
        acima = db().get(Organizacao, atual)
        atual = None if acima is None else acima.matriz_id
    if matriz_id != o.matriz_id:
        _registrar_alteracao(o, "matriz", _nome_de(o.matriz_id), m.nome)
        o.matriz_id = matriz_id
        _atualizada(o)
    return dto(o)


def _nome_de(org_id: int | None) -> str | None:
    o = None if org_id is None else db().get(Organizacao, org_id)
    return None if o is None else o.nome


def _exigir_cnpj_livre(documento: str | None, proprio_id: int | None) -> None:
    doc = None if texto(documento) is None else re.sub(r"\D", "", documento)
    if not doc:
        return
    outro = next((x for x in por_documento(doc) if x.id != proprio_id), None)
    if outro is not None:
        raise conflito(f"Já existe um cliente com este CNPJ: {outro.nome}.")


def _preencher(o: Organizacao, r: OrganizacaoReq) -> None:
    """Só mexe no que VEIO na requisição: campo ausente fica como está (antes, mandar só o nome
    apagava CNPJ, telefone e observações). Mandar o campo vazio ou nulo continua limpando."""
    veio = r.informado
    if veio("documento"):
        doc = texto(r.documento)
        o.documento = None if doc is None else texto(re.sub(r"\D", "", doc))
    if veio("nome_fantasia"):
        o.nome_fantasia = texto(r.nome_fantasia)
    if r.cliente_desde is not None and r.cliente_desde != o.cliente_desde:
        # "Cliente desde" informado à mão (quem já era cliente antes do CRM): só a gestão acerta.
        exigir_gestao()
        if o.id is not None:
            _registrar_alteracao(o, "clienteDesde", _str(o.cliente_desde), _str(r.cliente_desde))
        o.cliente_desde = r.cliente_desde
    situacao = _situacao(r.situacao)
    if situacao is not None:
        o.situacao = situacao
        if situacao == Situacao.CLIENTE and o.cliente_desde is None:
            o.cliente_desde = hoje()
    for campo in ("segmento", "telefone", "email", "site", "endereco", "cidade", "observacoes"):
        if veio(campo):
            setattr(o, campo, texto(getattr(r, campo)))
    if veio("uf"):
        uf = texto(r.uf)
        o.uf = None if uf is None else uf.upper()


def _mudar(o: Organizacao, campo: str, atributo: str, depois) -> bool:
    """Troca o valor e registra a alteração; devolve se mudou. Para números, 40 e 40.00 são iguais."""
    antes = getattr(o, atributo)
    if antes == depois:
        return False
    _registrar_alteracao(o, campo, _str(antes), _str(depois))
    setattr(o, atributo, depois)
    return True


def _registrar_alteracao(o: Organizacao, campo: str, antes: str | None, depois: str | None) -> None:
    db().add(OrganizacaoAlteracao(organizacao=o, campo=campo, antes=antes, depois=depois, usuario=refs.eu_usuario()))


def _cortar(v) -> str | None:
    """Valor de texto para o registro de alterações (a coluna guarda um trecho, não o texto inteiro)."""
    return None if v is None else str(v)[:3000]


def _opcao(valor: str | None, validas, nome: str) -> str | None:
    v = texto(valor)
    if v is None:
        return None
    if v not in validas:
        raise invalido(f"{nome} inválido(a): {v}")
    return v


def _str(v) -> str | None:
    if v is None:
        return None
    # Número sem zeros à direita e sem notação científica ("5000", "40.5").
    return format(v.normalize(), "f") if isinstance(v, Decimal) else str(v)


# ---------------------------------------------------------------- juntar cadastros duplicados


def mesclar(principal_id: int, duplicado_id: int | None) -> dict:
    """Junta um cadastro duplicado no principal (só gestão): contatos, oportunidades, atividades,
    leads, relacionamento, histórico e anexos passam para o principal; campos vazios do
    principal são completados com os do duplicado; o duplicado é apagado."""
    exigir_gestao()
    if duplicado_id is None or principal_id == duplicado_id:
        raise invalido("Escolha outro cadastro para juntar a este.")
    p = _buscar(principal_id)
    d = _buscar(duplicado_id)
    # Gestor com time só junta cadastros do próprio time (os dois lados).
    exigir_editar(p)
    exigir_editar(d)
    nome_duplicado, doc_duplicado = d.nome, d.documento
    n_contatos = _mover(Contato, d, p)
    n_ops = _mover(Oportunidade, d, p)
    n_ativ = _mover(Atividade, d, p)
    n_leads = _mover(Lead, d, p)
    n_rel = _mover(Relacionamento, d, p)
    _mover(OrganizacaoAlteracao, d, p)
    n_anexos = _mover(Anexo, d, p)
    _mover(Contrato, d, p)  # sem isto os contratos do duplicado seriam apagados junto com ele (on delete cascade)
    from vantia.modulos.faturamento import servico as faturamentos  # importa aqui: o módulo de faturamento usa este

    faturamentos.juntar_clientes(d, p)  # o faturamento também (somando onde os dois têm o mesmo mês)

    # Completa o que o principal não tem.
    for atributo in ("nome_fantasia", "segmento", "telefone", "email", "site", "endereco", "cidade", "uf",
                     "periodicidade", "farol"):
        atual, outro = getattr(p, atributo), getattr(d, atributo)
        if (atual is None or not atual.strip()) and outro is not None and outro.strip():
            setattr(p, atributo, outro)
    if p.responsavel_id is None:
        p.responsavel = d.responsavel
    if d.situacao == Situacao.CLIENTE and p.situacao != Situacao.CLIENTE:
        p.situacao = Situacao.CLIENTE
    if d.cliente_desde is not None and (p.cliente_desde is None or d.cliente_desde < p.cliente_desde):
        p.cliente_desde = d.cliente_desde
    if d.ultimo_contato is not None and (p.ultimo_contato is None or d.ultimo_contato > p.ultimo_contato):
        p.ultimo_contato = d.ultimo_contato
    if d.observacoes is not None:
        obs = d.observacoes if p.observacoes is None else f"{p.observacoes}\n\n[De {nome_duplicado}] {d.observacoes}"
        p.observacoes = obs[:2000]
    # Filiais do duplicado passam para o principal; a matriz do duplicado vale se o principal não tiver.
    db().execute(update(Organizacao).where(Organizacao.matriz_id == d.id).values(matriz_id=p.id)
                 .execution_options(synchronize_session=False))
    if p.matriz_id is None and d.matriz_id is not None and d.matriz_id != p.id:
        p.matriz_id = d.matriz_id
    if p.matriz_id == d.id:
        p.matriz_id = None
    excluida = {"id": d.id, "nome": nome_duplicado, "documento": doc_duplicado}
    db().delete(d)
    db().flush()
    if p.documento is None and doc_duplicado is not None:
        p.documento = doc_duplicado
    _registrar_alteracao(p, "mesclagem", nome_duplicado + ("" if doc_duplicado is None else f" ({doc_duplicado})"), p.nome)
    publicar("organizacao.excluida", excluida)
    _atualizada(p)
    return {"organizacao": dto(p), "contatos": n_contatos, "oportunidades": n_ops, "atividades": n_ativ,
            "leads": n_leads, "relacionamentos": n_rel, "anexos": n_anexos}


def _mover(modelo, de: Organizacao, para: Organizacao) -> int:
    return db().execute(update(modelo).where(modelo.organizacao_id == de.id).values(organizacao_id=para.id)
                        .execution_options(synchronize_session=False)).rowcount
