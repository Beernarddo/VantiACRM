"""Webhooks de saída: o Vantia chama a URL de outro sistema quando um evento acontece.

Cadastro pelo administrador (Configurações > Integrações). A entrega é do trabalhador
(vantia/trabalhador.py), que usa `enfileirar_novos()` e `entregar_pendentes()` daqui.

Cada chamada é um POST com o evento em JSON e os cabeçalhos:
  X-Vantia-Evento: lead.criado
  X-Vantia-Entrega: <id da entrega>          (o mesmo em todas as tentativas: use para não processar duas vezes)
  X-Vantia-Assinatura: sha256=<HMAC-SHA256 do corpo com o segredo do webhook, em hexadecimal>
Resposta 2xx em até 10 s = entregue. Qualquer outra coisa = nova tentativa (1, 5, 30 min, 2 h, 6 h).
Depois de 20 falhas seguidas o webhook é desligado e o administrador vê o motivo na tela.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import logging
import time

import httpx
from sqlalchemy import text

from vantia.nucleo import rede, seguranca
from vantia.nucleo.acesso import eu
from vantia.nucleo.comum import agora, exigir, max_tam, texto
from vantia.nucleo.db import SISTEMA, db, transacao
from vantia.nucleo.erros import NegocioException, invalido
from vantia.nucleo.eventos import CATALOGO, casa, como_envelope, publicar
from vantia.nucleo.rotas import _padrao

log = logging.getLogger("vantia.webhooks")

MAX_POR_EMPRESA = 10
ESPERAS_MIN = [1, 5, 30, 120, 360]   # depois da 1ª, 2ª... falha; acabou a lista = desiste dessa entrega
FALHAS_PARA_DESLIGAR = 20
TEMPO_LIMITE = 10.0
# Uma volta do trabalhador não passa disto entregando webhooks (o resto fica para a próxima volta):
# um destino lento de um cliente não segura as rotinas de todos.
TEMPO_DA_VOLTA = 30.0


def _auditar(acao: str, detalhe: str) -> None:
    try:
        from vantia.modulos.auditoria.servico import anotar

        anotar(acao, detalhe)
    except Exception:  # noqa: BLE001  a auditoria não pode impedir a ação, mas a falha tem de aparecer no log
        log.error("A auditoria de %s não foi gravada", acao, exc_info=True)


def _endereco_publico(url: str) -> None:
    """Só http(s) e só para fora: impede usar o Vantia para alcançar a rede interna do servidor.
    A regra mora em vantia/nucleo/rede.py (a mesma das conexões, do aviso no celular e do SMTP)."""
    rede.conferir_url(url, ao_salvar=True)


def _pedir(url: str, corpo: bytes, cabecalhos: dict) -> httpx.Response:
    """A chamada HTTP em si (os testes trocam esta função). Confere o endereço, conecta no IP conferido,
    não segue redirecionamento e NÃO lê o corpo da resposta (só o status interessa)."""
    return rede.pedir("POST", url, conteudo=corpo, cabecalhos=cabecalhos, tempo=TEMPO_LIMITE, max_resposta=0)


def _padroes(eventos: list[str] | None) -> str:
    lista = [e.strip() for e in (eventos or []) if e and e.strip()]
    if not lista:
        lista = ["*"]
    for e in lista:
        if e != "*" and not any(casa(t, [e]) for t in CATALOGO):
            raise invalido(f"Evento desconhecido: {e}")
    return ",".join(dict.fromkeys(lista))[:1000]


def _dto(w) -> dict:
    return {"id": w["id"], "nome": w["nome"], "url": w["url"], "eventos": w["eventos"].split(","),
            "ativo": w["ativo"], "falhasSeguidas": w["falhas_seguidas"], "ultimoStatus": w["ultimo_status"],
            "ultimoEnvio": w["ultimo_envio"], "desligadoMotivo": w["desligado_motivo"], "criadoEm": w["criado_em"]}


def catalogo() -> list[dict]:
    return [{"evento": k, "descricao": v} for k, v in CATALOGO.items() if k != "teste.ping"]


def listar() -> list[dict]:
    return [_dto(w) for w in db().execute(text("select * from webhooks order by id")).mappings()]


def criar(nome: str | None, url: str | None, eventos: list[str] | None) -> dict:
    nome = max_tam(exigir(texto(nome), "Dê um nome para o webhook."), 80, "Nome muito longo.")
    url = max_tam(exigir(texto(url), "Informe o endereço (URL)."), 500, "Endereço muito longo.")
    _endereco_publico(url)
    if db().execute(text("select count(*) from webhooks")).scalar_one() >= MAX_POR_EMPRESA:
        raise NegocioException(409, f"Limite de {MAX_POR_EMPRESA} webhooks. Exclua um para criar outro.")
    segredo = "whsec_" + seguranca.aleatorio(24)
    wid = db().execute(text(
        "insert into webhooks (empresa_id, nome, url, eventos, segredo, criado_por_id, criado_em) "
        "values (:e, :n, :u, :ev, :s, :c, :em) returning id"),
        {"e": eu().empresa_id, "n": nome, "u": url, "ev": _padroes(eventos), "s": seguranca.cifrar(segredo),
         "c": eu().id, "em": agora()}).scalar_one()
    _auditar("WEBHOOK", f"Criou o webhook {nome}")
    # O segredo aparece só agora: quem recebe usa para conferir a assinatura.
    return {"webhook": _um(wid), "segredo": segredo}


def _um(wid: int) -> dict:
    w = db().execute(text("select * from webhooks where id = :i"), {"i": wid}).mappings().first()
    if w is None:
        raise NegocioException.nao_encontrado("Webhook")
    return _dto(w)


def atualizar(wid: int, nome: str | None, url: str | None, eventos: list[str] | None, ativo: bool | None) -> dict:
    atual = _um(wid)
    campos, p = [], {"i": wid}
    if texto(nome) is not None:
        campos.append("nome = :n")
        p["n"] = max_tam(texto(nome), 80, "Nome muito longo.")
    if texto(url) is not None and texto(url) != atual["url"]:
        _endereco_publico(texto(url))
        campos.append("url = :u")
        p["u"] = max_tam(texto(url), 500, "Endereço muito longo.")
    if eventos is not None:
        campos.append("eventos = :ev")
        p["ev"] = _padroes(eventos)
    if ativo is not None:
        # Religar zera a contagem de falhas e o motivo do desligamento automático.
        campos.append("ativo = :a, falhas_seguidas = 0, desligado_motivo = null")
        p["a"] = ativo
    if campos:
        db().execute(text(f"update webhooks set {', '.join(campos)} where id = :i"), p)
        _auditar("WEBHOOK", f"Alterou o webhook {atual['nome']}")
    return _um(wid)


def excluir(wid: int) -> None:
    w = _um(wid)
    db().execute(text("delete from webhooks where id = :i"), {"i": wid})
    _auditar("WEBHOOK", f"Excluiu o webhook {w['nome']}")


def testar(wid: int) -> dict:
    """Dispara um evento de teste só para este webhook e devolve o que o outro lado respondeu."""
    w = db().execute(text("select * from webhooks where id = :i"), {"i": wid}).mappings().first()
    if w is None:
        raise NegocioException.nao_encontrado("Webhook")
    envelope = {"id": 0, "evento": "teste.ping", "em": agora().isoformat(), "empresaId": w["empresa_id"],
                "dados": {"mensagem": "Teste do Vantia CRM", "webhook": w["nome"]}}
    status, erro = _postar(w["url"], seguranca.decifrar(w["segredo"]), envelope, entrega_id=0)
    return {"ok": erro is None, "status": status, "erro": erro}


def entregas(wid: int) -> list[dict]:
    _um(wid)
    linhas = db().execute(text(
        "select e.id, e.situacao, e.tentativas, e.status_http, e.erro, e.criado_em, e.entregue_em, e.proxima_tentativa, "
        "ev.tipo, ev.id as evento_id from webhook_entregas e join eventos ev on ev.id = e.evento_id "
        "where e.webhook_id = :w order by e.id desc limit 50"), {"w": wid}).mappings()
    return [{"id": x["id"], "evento": x["tipo"], "eventoId": x["evento_id"], "situacao": x["situacao"],
             "tentativas": x["tentativas"], "status": x["status_http"], "erro": x["erro"], "criadoEm": x["criado_em"],
             "entregueEm": x["entregue_em"],
             "proximaTentativa": x["proxima_tentativa"] if x["situacao"] == "PENDENTE" else None} for x in linhas]


def eventos_desde(desde: int | None, limite: int | None, tipos: str | None) -> dict:
    """Consulta de eventos para integrações que preferem buscar (GET /api/integracao/v1/eventos)."""
    lim = min(max(limite or 100, 1), 500)
    padroes = [t for t in (tipos or "").split(",") if t.strip()]
    linhas = db().execute(text(
        "select * from eventos where id > :d and usuarios is null order by id limit :l"),
        {"d": max(desde or 0, 0), "l": lim}).mappings().all()
    itens = [como_envelope(x) for x in linhas if casa(x["tipo"], padroes)]
    return {"eventos": itens, "ultimoId": linhas[-1]["id"] if linhas else max(desde or 0, 0), "temMais": len(linhas) == lim}


def ping_integracao() -> dict:
    """Publica um evento de teste na empresa (aparece no WebSocket e nos webhooks que assinam teste.ping ou *)."""
    publicar("teste.ping", {"mensagem": "Teste do Vantia CRM", "por": eu().nome})
    return {"ok": True}


# ---------------------------------------------------------------- entrega (chamado pelo trabalhador)


def _postar(url: str, segredo: str, envelope: dict, entrega_id: int) -> tuple[int | None, str | None]:
    corpo = json.dumps(envelope, default=_padrao, ensure_ascii=False, separators=(",", ":")).encode()
    assinatura = hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    try:
        # O endereço é conferido de novo a cada envio (o DNS pode ter mudado depois do cadastro) e a
        # conexão é feita no IP conferido.
        r = _pedir(url, corpo, {
            "Content-Type": "application/json", "User-Agent": "Vantia-CRM-Webhook/1",
            "X-Vantia-Evento": envelope["evento"], "X-Vantia-Entrega": str(entrega_id),
            "X-Vantia-Assinatura": "sha256=" + assinatura})
        return r.status_code, None if 200 <= r.status_code < 300 else f"Respondeu {r.status_code}"
    except NegocioException as e:
        return None, e.mensagem
    except httpx.TimeoutException:
        return None, f"Sem resposta em {int(TEMPO_LIMITE)} s"
    except Exception as e:  # noqa: BLE001
        return None, f"Não conectou ({type(e).__name__})"


def enfileirar_novos() -> int:
    """Cria as entregas dos eventos ainda não distribuídos (um ponteiro guarda até onde já leu)."""
    with transacao(SISTEMA) as s:
        # Trava o ponteiro: dois trabalhadores não enfileiram o mesmo evento.
        ultimo = int(s.execute(text("select valor from plataforma_config where nome = 'webhooks.ultimo_evento' for update")).scalar_one())
        novos = s.execute(text(
            "select id, empresa_id, tipo from eventos where id > :u and usuarios is null order by id limit 500"), {"u": ultimo}).mappings().all()
        if not novos:
            return 0
        ganchos: dict[int, list] = {}
        # Conta suspensa não recebe webhook (os eventos dela passam sem virar entrega).
        for w in s.execute(text("select w.id, w.empresa_id, w.eventos from webhooks w join empresas e on e.id = w.empresa_id "
                                "where w.ativo = true and e.ativa = true")).mappings():
            ganchos.setdefault(w["empresa_id"], []).append(w)
        criadas = 0
        agora_ = dt.datetime.now()
        for ev in novos:
            for w in ganchos.get(ev["empresa_id"], ()):
                if casa(ev["tipo"], w["eventos"].split(",")):
                    s.execute(text(
                        "insert into webhook_entregas (empresa_id, webhook_id, evento_id, proxima_tentativa, criado_em) "
                        "values (:e, :w, :ev, :a, :a) on conflict do nothing"),
                        {"e": ev["empresa_id"], "w": w["id"], "ev": ev["id"], "a": agora_})
                    criadas += 1
        s.execute(text("update plataforma_config set valor = :v where nome = 'webhooks.ultimo_evento'"), {"v": str(novos[-1]["id"])})
        return criadas


def entregar_pendentes(lote: int = 50) -> int:
    """Entrega o que está na vez. Cada entrega em transação própria (uma falha não segura as outras).

    Um destino que falhou nesta volta não é tentado de novo na mesma volta, e a volta inteira tem um
    teto de tempo (TEMPO_DA_VOLTA): o que sobrar fica para a próxima.
    """
    with transacao(SISTEMA) as s:
        pendentes = [(r[0], r[1]) for r in s.execute(text(
            "select id, webhook_id from webhook_entregas where situacao = 'PENDENTE' and proxima_tentativa <= :a order by id limit :l"),
            {"a": dt.datetime.now(), "l": lote})]
    feitas = 0
    com_falha: set[int] = set()
    fim = time.monotonic() + TEMPO_DA_VOLTA
    for eid, wid in pendentes:
        if wid in com_falha:
            continue
        if time.monotonic() > fim:
            break
        try:
            with transacao(SISTEMA) as s:
                e = s.execute(text(
                    "select e.id, e.tentativas, e.webhook_id, w.url, w.segredo, w.ativo, w.falhas_seguidas, emp.ativa as empresa_ativa, "
                    "ev.id as evento_id, ev.tipo, ev.criado_em, ev.empresa_id, ev.dados "
                    "from webhook_entregas e join webhooks w on w.id = e.webhook_id join eventos ev on ev.id = e.evento_id "
                    "join empresas emp on emp.id = w.empresa_id "
                    "where e.id = :i and e.situacao = 'PENDENTE' for update of e skip locked"), {"i": eid}).mappings().first()
                if e is None:
                    continue
                agora_ = dt.datetime.now()
                if not e["ativo"] or not e["empresa_ativa"]:
                    s.execute(text("update webhook_entregas set situacao = 'FALHOU', erro = :m where id = :i"),
                              {"i": eid, "m": "Webhook desligado" if not e["ativo"] else "Conta suspensa"})
                    continue
                evento = {"id": e["evento_id"], "tipo": e["tipo"], "criado_em": e["criado_em"],
                          "empresa_id": e["empresa_id"], "dados": e["dados"]}
                status, erro = _postar(e["url"], seguranca.decifrar(e["segredo"]), como_envelope(evento), entrega_id=eid)
                tent = e["tentativas"] + 1
                if erro is None:
                    s.execute(text("update webhook_entregas set situacao = 'ENTREGUE', tentativas = :t, status_http = :s, "
                                   "erro = null, entregue_em = :a where id = :i"), {"t": tent, "s": status, "a": agora_, "i": eid})
                    s.execute(text("update webhooks set falhas_seguidas = 0, ultimo_status = :s, ultimo_envio = :a where id = :w"),
                              {"s": status, "a": agora_, "w": e["webhook_id"]})
                else:
                    com_falha.add(wid)
                    acabou = tent > len(ESPERAS_MIN)
                    proxima = agora_ if acabou else agora_ + dt.timedelta(minutes=ESPERAS_MIN[tent - 1])
                    s.execute(text("update webhook_entregas set situacao = :sit, tentativas = :t, status_http = :s, erro = :er, "
                                   "proxima_tentativa = :p where id = :i"),
                              {"sit": "FALHOU" if acabou else "PENDENTE", "t": tent, "s": status, "er": erro[:300], "p": proxima, "i": eid})
                    falhas = e["falhas_seguidas"] + 1
                    desligar = falhas >= FALHAS_PARA_DESLIGAR
                    s.execute(text("update webhooks set falhas_seguidas = :f, ultimo_status = :s, ultimo_envio = :a, "
                                   "ativo = case when :d then false else ativo end, "
                                   "desligado_motivo = case when :d then :m else desligado_motivo end where id = :w"),
                              {"f": falhas, "s": status, "a": agora_, "d": desligar, "w": e["webhook_id"],
                               "m": f"Desligado sozinho depois de {FALHAS_PARA_DESLIGAR} falhas seguidas. Último erro: {erro}"[:200]})
                feitas += 1
        except Exception:  # noqa: BLE001
            log.exception("Entrega %s falhou de forma inesperada", eid)
    return feitas


def limpar_antigos(dias_eventos: int = 30) -> None:
    """Eventos e entregas com mais de 30 dias saem do banco (as entregas vão junto, por cascata)."""
    with transacao(SISTEMA) as s:
        s.execute(text("delete from eventos where criado_em < :c"), {"c": dt.datetime.now() - dt.timedelta(days=dias_eventos)})
