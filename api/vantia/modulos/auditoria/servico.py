"""Registro de quem fez o quê. Grava por SQL direto porque também registra eventos sem login
completo (senha errada, esqueci a senha) e ações da Vantia. Falha ao registrar nunca derruba a
ação principal.
"""
from __future__ import annotations

import datetime as dt
import logging

from sqlalchemy import text

from vantia.nucleo.acesso import eu_ou_none, ip_atual
from vantia.nucleo.comum import TAMANHO_PAGINA, agora, pagina_de
from vantia.nucleo.db import SISTEMA, db, empresa_atual, transacao

log = logging.getLogger("vantia.auditoria")

# Ações registradas, com o nome para a tela.
ACOES: dict[str, str] = {
    "LOGIN": "Entrou",
    "LOGIN_FALHOU": "Senha errada",
    "LOGIN_RECUSADO": "Senha certa, acesso bloqueado",
    "LOGIN_2FA_FALHOU": "Código de verificação errado",
    "SENHA_TROCADA": "Trocou a senha",
    "SENHA_ESQUECIDA": "Pediu link de nova senha",
    "SENHA_REDEFINIDA": "Redefiniu a senha pelo link",
    "2FA_ATIVADA": "Ativou a verificação em duas etapas",
    "2FA_DESATIVADA": "Desativou a verificação em duas etapas",
    "USUARIO_CRIADO": "Criou usuário",
    "USUARIO_ALTERADO": "Alterou usuário",
    "USUARIO_SENHA": "Gerou senha provisória",
    "EXCLUSAO": "Excluiu registro",
    "CONFIGURACAO": "Mudou configuração",
    "CHAVE_API": "Chave de API",
    "CANAL": "Canal de mensagens",
    "LOJA": "Loja virtual",
    "VANTIA_ACESSO": "Suporte da Vantia entrou na conta",
    "VANTIA_CONTA": "Vantia alterou a conta",
    "VANTIA_TESTE": "Teste grátis",
    "VANTIA_TESTE_FIM": "Teste grátis acabou",
    "VANTIA_CONVERSAO": "Virou cliente pagante",
    "CONTA_CRIADA": "Conta criada",
}

_INSERT = text("insert into auditoria (empresa_id, usuario_id, usuario_nome, acao, detalhe, ip, em) "
               "values (:e, :u, :n, :a, :d, :ip, :em)")


def _corta(s: str | None, maximo: int) -> str | None:
    return s if s is None or len(s) <= maximo else s[:maximo]


def anotar(acao: str, detalhe: str | None = None) -> None:
    """Ação do usuário logado, na empresa dele. Sem usuário logado, não registra nada."""
    u = eu_ou_none()
    if u is None:
        return
    nome = u.nome + (f" (suporte Vantia: {u.suporte_vantia})" if u.suporte_vantia is not None else "")
    registrar(u.empresa_id, u.id, nome, acao, detalhe)


def registrar(empresa_id: int | None, usuario_id: int | None, usuario_nome: str | None, acao: str,
              detalhe: str | None = None) -> None:
    """Ação com empresa e pessoa explícitas (login, ações da Vantia)."""
    if empresa_id is None or empresa_id <= 0:
        return
    p = {"e": empresa_id, "u": usuario_id, "n": _corta(usuario_nome, 160), "a": acao, "d": _corta(detalhe, 500),
         "ip": _corta(ip_atual(), 60), "em": agora()}
    try:
        if empresa_atual() in (empresa_id, SISTEMA):
            # Dentro da transação da ação: se a ação for desfeita, o registro some junto. O ponto de
            # retorno garante que uma falha aqui desfaz só o registro.
            with db().begin_nested():
                db().execute(_INSERT, p)
        else:
            # Fora de uma transação da empresa (login, esqueci a senha): grava numa própria.
            with transacao(empresa_id) as s:
                s.execute(_INSERT, p)
    except Exception:  # noqa: BLE001  a auditoria não pode impedir o login ou a ação
        log.error("Não registrou a auditoria %s", acao, exc_info=True)


def listar(acao: str | None, usuario_id: int | None, de: dt.date | None, ate: dt.date | None, pagina: int | None) -> dict:
    """Lista da empresa logada (o administrador e a sessão de suporte)."""
    onde, p = [], {}
    if acao is not None and acao.strip():
        onde.append("acao = :acao")
        p["acao"] = acao
    if usuario_id is not None:
        onde.append("usuario_id = :usuario")
        p["usuario"] = usuario_id
    if de is not None:
        onde.append("em >= :de")
        p["de"] = dt.datetime.combine(de, dt.time.min)
    if ate is not None:
        onde.append("em < :ate")
        p["ate"] = dt.datetime.combine(ate + dt.timedelta(days=1), dt.time.min)
    where = (" where " + " and ".join(onde)) if onde else ""
    pg = 0 if pagina is None or pagina < 0 else min(pagina, 100_000)
    total = db().execute(text("select count(*) from auditoria" + where), p).scalar_one()
    linhas = db().execute(text("select * from auditoria" + where + " order by em desc, id desc limit :lim offset :off"),
                          {**p, "lim": TAMANHO_PAGINA, "off": pg * TAMANHO_PAGINA}).mappings().all()
    itens = [{"id": x["id"], "acao": x["acao"], "acaoNome": ACOES.get(x["acao"], x["acao"]), "usuarioId": x["usuario_id"],
              "usuarioNome": x["usuario_nome"], "detalhe": x["detalhe"], "ip": x["ip"], "em": x["em"]} for x in linhas]
    return pagina_de(itens, pg, total)
