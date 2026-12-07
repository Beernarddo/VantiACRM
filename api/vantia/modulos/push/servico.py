"""Avisos no celular e no computador (Web Push), mesmo com o Vantia fechado: tarefa chegando na hora,
mensagem nova de cliente no WhatsApp e mensagem do chat da equipe. Cada pessoa liga em Meu perfil,
por aparelho. Tabela sem entidade (push_inscricoes): SQL direto.

Todo aviso também vira o evento `notificacao.criada` só para a pessoa (a tela aberta mostra na hora).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

import httpx
from sqlalchemy import text

from vantia.config import config
from vantia.modulos.push import webpush
from vantia.nucleo.acesso import eu
from vantia.nucleo.comum import agora
from vantia.nucleo.db import como_sistema, db, empresa_atual
from vantia.nucleo.erros import invalido
from vantia.nucleo.eventos import publicar

log = logging.getLogger("vantia.push")


@dataclass(frozen=True)
class Aviso:
    titulo: str
    corpo: str | None
    link: str
    tag: str


_envios = ThreadPoolExecutor(max_workers=2, thread_name_prefix="web-push")
_chaves: webpush.Chaves | None = None
_trava = threading.Lock()
# Último aviso montado por usuário (para os testes conferirem sem serviço de push de verdade).
_ultimo: dict[int, Aviso] = {}


def chaves() -> webpush.Chaves:
    """Chaves VAPID da plataforma: geradas uma vez e guardadas em plataforma_config; depois ficam na memória.

    Lê e grava em transação própria (confirmada na hora): a chave que fica na memória tem de ser a que está
    no banco, mesmo que a requisição que a criou seja desfeita depois.
    """
    global _chaves
    with _trava:
        if _chaves is None:
            with como_sistema() as s:
                if _guardadas(s) is None:
                    nova = webpush.gerar()
                    # Dois processos podem tentar ao mesmo tempo: vale a que gravar primeiro.
                    s.execute(text("insert into plataforma_config (nome, valor) values ('vapid_privada', :pri), ('vapid_publica', :pub) "
                                   "on conflict (nome) do nothing"), {"pri": webpush.privada_texto(nova), "pub": nova.publica_base64()})
                _chaves = webpush.carregar(*_guardadas(s))
        return _chaves


def _guardadas(s) -> tuple[str, str] | None:
    v = {r["nome"]: r["valor"] for r in s.execute(text(
        "select nome, valor from plataforma_config where nome in ('vapid_privada', 'vapid_publica')")).mappings()}
    return (v["vapid_privada"], v["vapid_publica"]) if len(v) == 2 else None


def chave_publica() -> str:
    return chaves().publica_base64()


def inscrever(r) -> None:
    """r: endpoint, keys {p256dh, auth}, aparelho."""
    invalida = invalido("Inscrição de aviso inválida.")
    if (r is None or r.endpoint is None or not r.endpoint.startswith(("https://", "http://127.0.0.1:")) or r.keys is None
            or r.keys.get("p256dh") is None or r.keys.get("auth") is None):
        raise invalida
    try:
        webpush.de_bruta(webpush.de_b64(r.keys["p256dh"]))  # confere a chave
        webpush.de_b64(r.keys["auth"])
    except ValueError:
        raise invalida from None
    u = eu()
    # O endpoint é do aparelho: se ele estava inscrito por outra pessoa (até de outra empresa), passa a ser desta.
    with como_sistema() as s:
        s.execute(text("delete from push_inscricoes where endpoint = :e"), {"e": r.endpoint})
    db().execute(text("insert into push_inscricoes (empresa_id, usuario_id, endpoint, p256dh, auth, aparelho, criado_em) "
                      "values (:emp, :u, :e, :p, :a, :ap, :em)"),
                 {"emp": u.empresa_id, "u": u.id, "e": r.endpoint, "p": r.keys["p256dh"], "a": r.keys["auth"],
                  "ap": None if r.aparelho is None else r.aparelho[:160], "em": agora()})


def remover(endpoint: str | None) -> None:
    db().execute(text("delete from push_inscricoes where endpoint = :e and usuario_id = :u"), {"e": endpoint, "u": eu().id})


def aparelhos() -> int:
    return db().execute(text("select count(*) from push_inscricoes where usuario_id = :u"), {"u": eu().id}).scalar_one()


def teste() -> int:
    u = eu()
    return enviar(u.id, Aviso("Vantia CRM", f"Avisos ligados neste aparelho, {u.nome.split(' ')[0]}.", "#/visao-geral", "teste"))


def enviar(usuario_id: int, a: Aviso, empresa_id: int | None = None) -> int:
    """Manda para todos os aparelhos da pessoa (em segundo plano). Devolve quantos aparelhos.

    Precisa de transação aberta. `empresa_id` só é necessário como SISTEMA (rotinas), para o evento
    `notificacao.criada` saber de que empresa é.
    """
    _ultimo[usuario_id] = a
    dados = asdict(a)
    if empresa_atual() <= 0 and empresa_id is not None:
        dados["empresaId"] = empresa_id
    publicar("notificacao.criada", dados, usuarios=[usuario_id])
    subs = db().execute(text("select id, endpoint, p256dh, auth from push_inscricoes where usuario_id = :u"), {"u": usuario_id}).mappings().all()
    if not subs:
        return 0
    conteudo = json.dumps(asdict(a), ensure_ascii=False, separators=(",", ":")).encode()
    for s in subs:
        _envios.submit(_mandar, s["id"], s["endpoint"], s["p256dh"], s["auth"], conteudo)
    return len(subs)


def ultimo_para(usuario_id: int) -> Aviso | None:
    return _ultimo.get(usuario_id)


def _postar(endpoint: str, corpo: bytes, cabecalhos: dict) -> httpx.Response:
    """A chamada HTTP ao serviço de push do navegador (os testes trocam esta função)."""
    return httpx.post(endpoint, content=corpo, headers=cabecalhos, timeout=httpx.Timeout(15.0, connect=10.0))


def _mandar(id_: int, endpoint: str, p256dh: str, auth: str, conteudo: bytes) -> None:
    try:
        corpo = webpush.cifrar(conteudo, webpush.de_b64(p256dh), webpush.de_b64(auth))
        r = _postar(endpoint, corpo, {"Authorization": webpush.vapid(endpoint, chaves(), config().push_contato),
                                      "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
                                      "TTL": "86400", "Urgency": "high"})
        # 404/410: o aparelho cancelou a inscrição (desinstalou, limpou o navegador).
        if r.status_code in (404, 410):
            with como_sistema() as s:
                s.execute(text("delete from push_inscricoes where id = :i"), {"i": id_})
        elif r.status_code >= 300:
            log.warning("Push recusado (%s): %s", r.status_code, r.text)
    except Exception as e:  # noqa: BLE001
        log.warning("Falha ao enviar aviso: %s", e)


# ---------- quando avisar ----------


def lembrar_tarefas() -> None:
    """A cada minuto (trabalhador): tarefas com prazo nos próximos 10 minutos (ou que acabaram de vencer) e ainda
    não avisadas. Roda para todas as empresas, como SISTEMA."""
    agora_ = agora()
    with como_sistema():
        tarefas = db().execute(text(
            "select a.id, a.titulo, a.prazo, a.responsavel_id, a.empresa_id from atividades a "
            "where a.concluida = false and a.avisado_em is null and a.prazo is not null "
            "and a.prazo between :de and :ate "
            "and exists (select 1 from push_inscricoes p where p.usuario_id = a.responsavel_id)"),
            {"de": agora_ - dt.timedelta(minutes=30), "ate": agora_ + dt.timedelta(minutes=10)}).mappings().all()
        for t in tarefas:
            quando = f"às {t['prazo']:%H:%M}" if t["prazo"] > agora_ else "agora"
            enviar(t["responsavel_id"], Aviso(f"Tarefa {quando}", t["titulo"], "#/agenda/hoje", f"tarefa-{t['id']}"), t["empresa_id"])
            db().execute(text("update atividades set avisado_em = :a where id = :i"), {"a": agora_, "i": t["id"]})


def mensagem_recebida(m) -> None:
    """Mensagem de cliente no WhatsApp: avisa o dono da conversa (ou a gestão, se ainda não tem dono).
    m: canal.servico.Recebida. Chamar com transação aberta, depois de a mensagem estar gravada."""
    if m.usuario_id is not None:
        quem = [m.usuario_id]
    else:
        quem = [r[0] for r in db().execute(text(
            "select id from usuarios where empresa_id = :e and ativo = true and papel in ('ADMIN','GESTOR')"), {"e": m.empresa_id})]
    texto_ = m.texto[:140] + "…" if len(m.texto) > 140 else m.texto
    for u in quem:
        enviar(u, Aviso(f"{m.de} (WhatsApp)", texto_, m.link, f"msg-{m.link}"), m.empresa_id)
