"""Auditoria do Console Vantia: quem (operador) fez o quê, em qual alvo, quando e de qual IP.

Fica na tabela `console_auditoria` (V37), que é da plataforma: não pertence a empresa nenhuma, e a
API só consegue acrescentar e ler (o banco recusa alterar e apagar). Toda ação de operador passa por
`anotar` (equipe, senhas, 2FA, planos, preços, contas, teste grátis, suspensão e "entrar como
suporte"); o login do Console usa `registrar`, porque ainda não há operador logado.

Falha ao registrar nunca derruba a ação principal, mas vai para o log como erro.
"""
from __future__ import annotations

import logging

from sqlalchemy import text

from vantia.nucleo.acesso import ip_atual, operador_ou_none
from vantia.nucleo.comum import TAMANHO_PAGINA, agora, pagina_de
from vantia.nucleo.db import SISTEMA, db, empresa_atual, transacao

log = logging.getLogger("vantia.console")

# Ações registradas, com o nome para a tela.
ACOES: dict[str, str] = {
    "LOGIN": "Entrou no Console",
    "LOGIN_FALHOU": "Senha errada",
    "LOGIN_2FA_FALHOU": "Código de verificação errado",
    "2FA_CONFIGURADA": "Configurou a verificação em duas etapas",
    "SENHA_TROCADA": "Trocou a própria senha",
    "OPERADOR_CRIADO": "Criou operador",
    "OPERADOR_DESATIVADO": "Desativou operador",
    "OPERADOR_REATIVADO": "Reativou operador",
    "OPERADOR_2FA_ZERADA": "Zerou a verificação em duas etapas",
    "OPERADOR_SENHA": "Gerou senha provisória de operador",
    "PLANO_CRIADO": "Criou plano",
    "PLANO_ALTERADO": "Alterou plano",
    "MODULO_PRECO": "Mudou preço de módulo",
    "CONTA_CRIADA": "Criou conta",
    "CONTA_ALTERADA": "Alterou conta (plano, módulos, preço)",
    "CONTA_SUSPENSA": "Suspendeu conta",
    "CONTA_REATIVADA": "Reativou conta",
    "TESTE_ESTENDIDO": "Estendeu ou reabriu teste grátis",
    "CONTA_CONVERTIDA": "Converteu teste em cliente pagante",
    "SUPORTE": "Entrou como suporte numa conta",
}

_INSERT = text("insert into console_auditoria (operador_id, operador_nome, acao, alvo, detalhe, ip, em) "
               "values (:o, :n, :a, :alvo, :d, :ip, :em)")


def _corta(s: str | None, maximo: int) -> str | None:
    return s if s is None or len(s) <= maximo else s[:maximo]


def anotar(acao: str, alvo: str | None = None, detalhe: str | None = None) -> None:
    """Ação do operador logado (rotas do Console)."""
    o = operador_ou_none()
    registrar(None if o is None else o.id, None if o is None else o.nome, acao, alvo, detalhe)


def registrar(operador_id: int | None, operador_nome: str | None, acao: str, alvo: str | None = None,
              detalhe: str | None = None) -> None:
    """Ação com o operador explícito (login, comando do servidor)."""
    p = {"o": operador_id, "n": _corta(operador_nome, 160), "a": acao, "alvo": _corta(alvo, 200),
         "d": _corta(detalhe, 500), "ip": _corta(ip_atual(), 60), "em": agora()}
    try:
        if empresa_atual() == SISTEMA:
            # Dentro da transação da ação: se ela for desfeita, o registro some junto.
            with db().begin_nested():
                db().execute(_INSERT, p)
        else:
            with transacao(SISTEMA) as s:
                s.execute(_INSERT, p)
    except Exception:  # noqa: BLE001  a auditoria não pode impedir a ação
        log.error("Não registrou a auditoria do Console: %s", acao, exc_info=True)


def listar(acao: str | None, operador_id: int | None, pagina: int | None) -> dict:
    onde, p = [], {}
    if acao is not None and acao.strip():
        onde.append("acao = :acao")
        p["acao"] = acao
    if operador_id is not None:
        onde.append("operador_id = :operador")
        p["operador"] = operador_id
    where = (" where " + " and ".join(onde)) if onde else ""
    pg = 0 if pagina is None or pagina < 0 else min(pagina, 100_000)
    total = db().execute(text("select count(*) from console_auditoria" + where), p).scalar_one()
    linhas = db().execute(text("select * from console_auditoria" + where + " order by em desc, id desc limit :lim offset :off"),
                          {**p, "lim": TAMANHO_PAGINA, "off": pg * TAMANHO_PAGINA}).mappings().all()
    itens = [{"id": x["id"], "acao": x["acao"], "acaoNome": ACOES.get(x["acao"], x["acao"]), "operadorId": x["operador_id"],
              "operadorNome": x["operador_nome"], "alvo": x["alvo"], "detalhe": x["detalhe"], "ip": x["ip"], "em": x["em"]}
             for x in linhas]
    return pagina_de(itens, pg, total)
