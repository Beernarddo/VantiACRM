"""Entrada das pessoas de contato vindas de outro sistema (API de integração e conector): cria ou
atualiza linha a linha, no mesmo padrão de leads e oportunidades (integracao/recebimento.py): um item
com erro não desfaz os outros e campo que não veio mantém o valor atual.

Para não duplicar, o contato é procurado nesta ordem:
1. pelo `codigoExterno` (id do contato no outro sistema);
2. pelo mesmo nome dentro da mesma organização;
3. pelo mesmo telefone ou celular (só dígitos) dentro da mesma organização.

O outro sistema guarda muito número solto por setor ("Financeiro", sem pessoa): contato sem nome mas
com telefone é aceito, e o nome vira o departamento ou "Telefone" + o número.
"""
from __future__ import annotations

import re

from sqlalchemy import select

from vantia.modelos import Contato, Organizacao
from vantia.modulos.canal import telefones
from vantia.modulos.contato import servico
from vantia.modulos.integracao import texto
from vantia.modulos.integracao.recebimento import (
    ATUALIZADO,
    CRIADO,
    _Entrada,
    _executar,
    _exigir_tamanho,
    _organizacao,
    _responsavel,
    _resultado,
)
from vantia.modulos.integracao.texto import limpo
from vantia.nucleo.db import db
from vantia.nucleo.erros import invalido

# Papel aceito -> coluna do contato. A chave é o texto sem acento, espaço nem maiúscula.
_PAPEIS = {
    "legal": "papel_legal", "representantelegal": "papel_legal", "juridico": "papel_legal",
    "cobranca": "papel_cobranca", "financeiro": "papel_cobranca", "faturamento": "papel_cobranca",
    "autorizacao": "papel_autorizacao", "autorizador": "papel_autorizacao",
    "instalacao": "papel_instalacao", "tecnico": "papel_instalacao",
}
_SEPARADOR_DE_PAPEIS = re.compile(r"[,;|/]")
_NOME_SO_COM_NUMERO = "Telefone "


class ContatoEntrada(_Entrada):
    """Tudo texto. `papeis` aceita lista ou texto separado por vírgula; os `papel...` avulsos aceitam
    true/false ou "sim"/"não" (para o sistema que guarda um campo por papel)."""

    codigo_externo: str | None = None
    nome: str | None = None
    empresa: str | None = None
    cnpj: str | None = None
    email: str | None = None
    telefone: str | None = None
    celular: str | None = None
    ramal: str | None = None
    cargo: str | None = None
    departamento: str | None = None
    papeis: list[str | None] | str | None = None
    papel_legal: bool | str | None = None
    papel_cobranca: bool | str | None = None
    papel_autorizacao: bool | str | None = None
    papel_instalacao: bool | str | None = None
    observacoes: str | None = None
    responsavel: str | None = None


def contatos(entrada: list[ContatoEntrada | None] | None, ignoradas: list[str], primeira_linha: int) -> dict:
    _exigir_tamanho(entrada)
    itens = [_executar(primeira_linha + i, None if e is None else e.codigo_externo, lambda e=e: _gravar(e))
             for i, e in enumerate(entrada)]
    return _resultado(itens, ignoradas)


def _gravar(e: ContatoEntrada | None) -> tuple[int, str]:
    if e is None:
        raise invalido("Item vazio.")
    codigo = limpo(e.codigo_externo)
    if codigo is not None and len(codigo) > 80:
        raise invalido("Código externo muito longo.")
    atual = None if codigo is None else db().execute(
        select(Contato).where(Contato.codigo_externo == codigo)).scalars().first()

    org = _organizacao(e.empresa, e.cnpj, None, None)
    if org is None and atual is not None and atual.organizacao_id is not None:
        org = db().get(Organizacao, atual.organizacao_id)
    nome, telefone, celular = limpo(e.nome), limpo(e.telefone), limpo(e.celular)
    departamento, ramal = limpo(e.departamento), limpo(e.ramal)
    # Nome e telefone só identificam alguém dentro de uma organização (contato avulso casa só pelo código).
    if atual is None and org is not None:
        atual = _ja_cadastrado(org.id, codigo is not None, nome, departamento, telefone, celular, ramal)

    if nome is None and atual is None:
        numero = telefone or celular
        if numero is None:
            raise invalido("Informe o nome ou um telefone do contato.")
        nome = (departamento or _NOME_SO_COM_NUMERO + numero)[:120]

    def ou(novo, campo: str):
        """Na atualização, campo que não veio mantém o valor atual."""
        return novo if novo is not None or atual is None else getattr(atual, campo)

    papeis = _papeis(e.papeis)

    def papel(campo: str, avulso: bool | str | None) -> bool:
        """O campo avulso manda; depois a lista `papeis`; sem nenhum dos dois, fica como está."""
        v = _sim_ou_nao(avulso, campo)
        if v is not None:
            return v
        if papeis is not None:
            return campo in papeis
        return atual is not None and getattr(atual, campo)

    req = servico.ContatoReq(
        nome=ou(nome, "nome"), email=ou(limpo(e.email), "email"), telefone=ou(telefone, "telefone"),
        celular=ou(celular, "celular"), ramal=ou(ramal, "ramal"), cargo=ou(limpo(e.cargo), "cargo"),
        departamento=ou(departamento, "departamento"), observacoes=ou(limpo(e.observacoes), "observacoes"),
        organizacao_id=None if org is None else org.id,
        # Vazio = quem envia (na atualização, mantém o atual).
        responsavel_id=_responsavel(e.responsavel),
        papel_legal=papel("papel_legal", e.papel_legal), papel_cobranca=papel("papel_cobranca", e.papel_cobranca),
        papel_autorizacao=papel("papel_autorizacao", e.papel_autorizacao),
        papel_instalacao=papel("papel_instalacao", e.papel_instalacao),
    )
    servico.validar(req)
    # Os serviços normais do contato gravam (e publicam contato.criado / contato.atualizado); o modelo
    # indexa os dígitos de telefone e celular, que é por onde a busca e o WhatsApp acham o contato.
    if atual is not None:
        id_, acao = servico.atualizar(atual.id, req)["id"], ATUALIZADO
    else:
        id_, acao = servico.criar(req)["id"], CRIADO
        atual = db().get(Contato, id_)
    # Contato achado pelo nome ou pelo telefone passa a ser reconhecido pelo código no próximo envio.
    if codigo is not None and atual.codigo_externo is None:
        atual.codigo_externo = codigo
    return id_, acao


# ---------------------------------------------------------------- quem já está cadastrado


def _ja_cadastrado(organizacao_id: int, com_codigo: bool, nome: str | None, departamento: str | None,
                   telefone: str | None, celular: str | None, ramal: str | None) -> Contato | None:
    """O contato da organização com o mesmo nome ou, sem isso, com o mesmo número."""
    candidatos = servico.da_organizacao(organizacao_id)
    if com_codigo:
        # Quem já tem código é outro registro no sistema de origem (dois "Financeiro" com ids diferentes).
        candidatos = [c for c in candidatos if c.codigo_externo is None]
    if nome is not None:
        k = texto.chave(nome)
        for c in candidatos:
            if texto.chave(c.nome) == k:
                return c
    for c in candidatos:
        # (número que chegou, número cadastrado, o campo é o de celular?)
        pares = ((telefone, c.telefone, False), (telefone, c.celular, True), (celular, c.telefone, True), (celular, c.celular, True))
        for novo, cadastrado, campo_celular in pares:
            if novo is not None and cadastrado is not None and telefones.mesmo(novo, cadastrado) \
                    and _mesma_pessoa(c, nome, departamento, ramal, campo_celular or _e_celular(novo)):
                return c
    return None


def _mesma_pessoa(c: Contato, nome: str | None, departamento: str | None, ramal: str | None, por_celular: bool) -> bool:
    """O número é o mesmo; a pessoa também? Telefone fixo é dividido (o tronco da empresa, com ramais):
    duas pessoas com nomes diferentes, dois setores ou dois ramais no mesmo fixo são contatos diferentes.
    Celular é de uma pessoa só."""
    if ramal is not None and c.ramal is not None and texto.chave(ramal) != texto.chave(c.ramal):
        return False
    if por_celular:
        return True
    if nome is not None:
        # O nome não bateu (já foi procurado): só é o mesmo se o cadastrado era um número solto.
        return _sem_nome_proprio(c)
    return not (_sem_nome_proprio(c) and departamento is not None and c.departamento is not None
                and texto.chave(departamento) != texto.chave(c.departamento))


def _sem_nome_proprio(c: Contato) -> bool:
    """Contato que entrou sem nome (o nome é o departamento ou "Telefone" + o número)."""
    return c.nome.startswith(_NOME_SO_COM_NUMERO) or (c.departamento is not None and texto.chave(c.nome) == texto.chave(c.departamento))


def _e_celular(numero: str) -> bool:
    """DDD + 9 + 8 dígitos (com ou sem o 55 na frente)."""
    d = telefones.digitos(numero).lstrip("0")
    if len(d) >= 12 and d.startswith("55"):
        d = d[2:]
    return len(d) == 11 and d[2] == "9"


# ---------------------------------------------------------------- papéis


def _papeis(v: list[str | None] | str | None) -> set[str] | None:
    """Colunas de papel marcadas em `papeis`. None = não veio (mantém como está)."""
    if v is None:
        return None
    partes = _SEPARADOR_DE_PAPEIS.split(v) if isinstance(v, str) else [p for p in v if p is not None]
    if isinstance(v, str) and limpo(v) is None:
        return None
    marcados = set()
    for p in partes:
        k = texto.chave(p)
        if not k:
            continue
        if k not in _PAPEIS:
            raise invalido(f"Papel desconhecido: {p.strip()} (use Legal, Cobrança, Autorização ou Instalação)")
        marcados.add(_PAPEIS[k])
    return marcados


def _sim_ou_nao(v: bool | str | None, campo: str) -> bool | None:
    if v is None or isinstance(v, bool):
        return v
    k = texto.chave(v)
    if not k:
        return None
    if k in ("sim", "s", "true", "1", "yes", "y", "verdadeiro", "x"):
        return True
    if k in ("nao", "n", "false", "0", "no", "falso"):
        return False
    raise invalido(f'Valor inválido em "{texto_camel(campo)}": {v} (use sim ou não)')


def texto_camel(campo: str) -> str:
    """papel_legal -> papelLegal (o nome do campo como chega na API)."""
    a, _, b = campo.partition("_")
    return a + b.capitalize()
