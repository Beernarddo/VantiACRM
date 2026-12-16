"""Etapas do funil de vendas: a lista da empresa, as regras de cada etapa (playbook, campos
obrigatórios, dias para esfriar) e o funil inicial de uma conta nova."""
from __future__ import annotations

import json

from sqlalchemy import func, select

from vantia.modelos import CampoPersonalizadoEntidade, Etapa, Oportunidade
from vantia.modulos.campo import servico as campos
from vantia.nucleo.acesso import exigir_gestao
from vantia.nucleo.comum import Req, buscar
from vantia.nucleo.db import db
from vantia.nucleo.erros import conflito, invalido

MAX_ETAPAS = 20  # o mesmo teto da importação que cria etapas (recebimento.MAXIMO_ETAPAS)
# Chance (%) da etapa criada sem informar a probabilidade (a mesma que `salvar` grava quando ela não vem).
PROBABILIDADE_PADRAO = 0


class EtapaReq(Req):
    """id None = etapa nova. A ordem da lista é a ordem do funil."""

    id: int | None = None
    nome: str | None = None
    probabilidade: int | None = None


class RegrasReq(Req):
    """Regras da etapa: playbook, campos exigidos para entrar e dias para esfriar (None = não avisa)."""

    playbook: str | None = None
    campos_obrigatorios: list[str] | None = None
    dias_esfriar: int | None = None


PADRAO = (EtapaReq(nome="Prospecção", probabilidade=10), EtapaReq(nome="Qualificação", probabilidade=25),
          EtapaReq(nome="Proposta", probabilidade=50), EtapaReq(nome="Negociação", probabilidade=75))

# Campos fixos da oportunidade que podem ser exigidos numa etapa (os personalizados entram como "c{id}").
_CAMPOS_FIXOS = {"valor": "Valor", "organizacao": "Empresa", "contato": "Contato",
                 "previsaoFechamento": "Previsão de fechamento", "produto": "Produto", "itens": "Itens da proposta"}


def chaves(texto_json: str | None) -> list[str]:
    """Lê a lista JSON de chaves gravada na etapa."""
    if texto_json is None or not texto_json.strip():
        return []
    try:
        lista = json.loads(texto_json)
    except ValueError:
        return []
    return list(lista) if isinstance(lista, list) and all(isinstance(k, str) for k in lista) else []


def dto(e: Etapa) -> dict:
    return {"id": e.id, "nome": e.nome, "ordem": e.ordem, "probabilidade": e.probabilidade, "playbook": e.playbook,
            "camposObrigatorios": chaves(e.campos_obrigatorios), "diasEsfriar": e.dias_esfriar}


def _em_ordem() -> list[Etapa]:
    return list(db().execute(select(Etapa).order_by(Etapa.ordem, Etapa.id)).scalars())


def etapas() -> list[dict]:
    return [dto(e) for e in _em_ordem()]


def campos_disponiveis() -> list[dict]:
    """Campos que podem ser exigidos numa etapa (fixos + personalizados da oportunidade), com o
    nome para mostrar. É a mesma lista do CamposDaOportunidade.disponiveis() do Java; fica aqui
    porque o funil não pode depender do módulo de oportunidades (que depende do funil)."""
    lista = [{"chave": k, "nome": v} for k, v in _CAMPOS_FIXOS.items()]
    lista += [{"chave": f"c{c['id']}", "nome": c["nome"]} for c in campos.listar(CampoPersonalizadoEntidade.OPORTUNIDADE)]
    return lista


def salvar_regras(id_: int, r: RegrasReq) -> dict:
    """Playbook, campos obrigatórios e "esfriar" de uma etapa. Admin e gestor."""
    exigir_gestao()
    e = buscar(Etapa, id_, "Etapa")
    playbook = None if r.playbook is None or not r.playbook.strip() else r.playbook.strip()
    if playbook is not None and len(playbook) > 2000:
        raise invalido("Playbook muito longo (máximo 2000 caracteres).")
    if r.dias_esfriar is not None and (r.dias_esfriar < 1 or r.dias_esfriar > 365):
        raise invalido("Dias para esfriar: de 1 a 365.")
    pedidas = list(dict.fromkeys(r.campos_obrigatorios or ()))
    existentes = {c["chave"] for c in campos_disponiveis()}
    for k in pedidas:
        if k not in existentes:
            raise invalido(f"Campo desconhecido: {k}")
    e.playbook = playbook
    e.dias_esfriar = r.dias_esfriar
    e.campos_obrigatorios = json.dumps(pedidas, ensure_ascii=False, separators=(",", ":")) if pedidas else None
    return dto(e)


def criar_padrao(empresa_id: int, lista=None) -> None:
    """Funil inicial de uma conta nova (as etapas do modelo escolhido no cadastro, ou o padrão).
    Roda no cadastro, como SISTEMA: por isso a empresa é informada. Cada item só precisa ter
    `nome` e `probabilidade` (EtapaReq ou SegmentoEtapa)."""
    for ordem, r in enumerate(PADRAO if lista is None else lista, start=1):
        db().add(Etapa(nome=r.nome, ordem=ordem, probabilidade=r.probabilidade or 0, empresa_id=empresa_id))
    db().flush()


def criar_no_fim(nome: str, maximo: int) -> Etapa:
    """Etapa nova no fim do funil, com a chance padrão (importação com "criar as etapas que faltarem").
    `maximo` é o teto de etapas que o funil pode ter depois desta."""
    n = nome.strip()
    if len(n) > 60:
        raise invalido(f'Nome de etapa muito longo: "{n[:60]}…" (máximo 60 caracteres).')
    atuais = _em_ordem()
    if len(atuais) >= maximo:
        raise invalido(f'A etapa "{n}" não existe e o funil já tem {len(atuais)} etapas (máximo {maximo}): '
                       "crie-a em Configurações > Conta e funil ou use uma etapa que já existe.")
    e = Etapa(nome=n, ordem=max((x.ordem for x in atuais), default=0) + 1, probabilidade=PROBABILIDADE_PADRAO)
    db().add(e)
    db().flush()
    return e


def salvar(novas: list[EtapaReq | None] | None) -> list[dict]:
    """Substitui o funil pela lista recebida: renomeia, reordena, cria e remove etapas."""
    if not novas:
        raise invalido("O funil precisa de pelo menos uma etapa.")
    if len(novas) > MAX_ETAPAS:
        raise invalido(f"O funil pode ter no máximo {MAX_ETAPAS} etapas.")
    nomes: set[str] = set()
    for r in novas:
        # Validação aqui (e não na declaração do corpo) porque o corpo é uma lista.
        if r is None or r.nome is None or not r.nome.strip():
            raise invalido("Toda etapa precisa de nome.")
        if len(r.nome.strip()) > 60:
            raise invalido("Nome de etapa muito longo.")
        if (r.probabilidade or 0) < 0 or (r.probabilidade or 0) > 100:
            raise invalido("Probabilidade vai de 0 a 100.")
        if r.nome.strip().lower() in nomes:
            raise invalido(f'Há duas etapas chamadas "{r.nome.strip()}".')
        nomes.add(r.nome.strip().lower())

    atuais = {e.id: e for e in _em_ordem()}
    mantidas: set[int] = set()
    for r in novas:
        if r.id is not None:
            if r.id not in atuais:
                raise invalido("Etapa não encontrada. Recarregue a tela.")
            mantidas.add(r.id)
    for e in atuais.values():
        if e.id in mantidas:
            continue
        n = db().execute(select(func.count()).select_from(Oportunidade).where(Oportunidade.etapa_id == e.id)).scalar_one()
        if n > 0:
            raise conflito(f'A etapa "{e.nome}" tem {n} oportunidade(s), inclusive fechadas. '
                           "Mova-as para outra etapa antes de remover.")
        db().delete(e)

    for ordem, r in enumerate(novas, start=1):
        if r.id is not None:
            e = atuais[r.id]
        else:
            e = Etapa()
            db().add(e)
        e.nome = r.nome.strip()
        e.ordem = ordem
        e.probabilidade = r.probabilidade or 0
    db().flush()
    return etapas()


def excluir(id_: int, mover_para: int | None) -> list[dict]:
    """Remove uma etapa (coluna do quadro). Se ela tem oportunidades (abertas ou fechadas), todas vão para
    `mover_para`, com uma linha no histórico de cada uma; lojas que criavam negócios nela também passam
    para lá. Os campos obrigatórios da etapa de destino não são cobrados: é reorganização do funil."""
    from vantia.modelos import HistoricoOportunidade, Loja
    from vantia.nucleo.acesso import eu

    e = buscar(Etapa, id_, "Etapa")
    atuais = _em_ordem()
    if len(atuais) <= 1:
        raise invalido("O funil precisa de pelo menos uma etapa.")
    ops = list(db().execute(select(Oportunidade).where(Oportunidade.etapa_id == e.id)).scalars())
    lojas = list(db().execute(select(Loja).where(Loja.etapa_id == e.id)).scalars())
    destino = None
    if ops or lojas:
        if mover_para is None or mover_para == e.id:
            raise conflito(f'A etapa "{e.nome}" tem {len(ops)} oportunidade(s), inclusive fechadas. '
                           "Escolha para qual etapa elas vão.")
        destino = buscar(Etapa, mover_para, "Etapa")
    usuario_id = eu().id
    for o in ops:
        db().add(HistoricoOportunidade(oportunidade_id=o.id, usuario_id=usuario_id,
                                       texto=f'A etapa "{e.nome}" saiu do funil: foi para "{destino.nome}".'))
        o.etapa = destino
    for loja in lojas:
        loja.etapa = destino
    db().flush()
    db().delete(e)
    db().flush()
    for ordem, x in enumerate((x for x in atuais if x.id != e.id), start=1):
        x.ordem = ordem
    db().flush()
    return etapas()
