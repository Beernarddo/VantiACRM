"""Fala com a API oficial do WhatsApp (Cloud API da Meta). Texto livre só vale até 24 h depois da
última mensagem do cliente; fora disso, a Meta exige um modelo aprovado (template).

`cfg` é a configuração do canal já decifrada (dict com phoneNumberId, token, appSecret, verifyToken, numero).
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field

import httpx

from vantia.config import config


class ErroWhatsapp(Exception):
    """A Meta recusou ou não respondeu (a mensagem já vem pronta para a tela)."""


@dataclass(frozen=True)
class Envio:
    id_externo: str | None
    erro: str | None


@dataclass(frozen=True)
class Recebida:
    """Mensagem recebida, já tirada do JSON da Meta."""

    de: str
    nome: str | None
    id: str
    texto: str
    quando: int


@dataclass(frozen=True)
class StatusMudou:
    id: str
    status: str
    erro: str | None


@dataclass(frozen=True)
class Evento:
    mensagens: list[Recebida] = field(default_factory=list)
    status: list[StatusMudou] = field(default_factory=list)


def _base() -> str:
    return config().whatsapp_api.rstrip("/")


def _pedir(metodo: str, url: str, *, token: str, corpo: dict | None = None, limite: float = 20.0) -> httpx.Response:
    """A chamada HTTP em si (os testes trocam esta função por uma Meta de mentira)."""
    cabecalhos = {"Authorization": "Bearer " + token}
    conteudo = None
    if corpo is not None:
        cabecalhos["Content-Type"] = "application/json"
        conteudo = json.dumps(corpo, ensure_ascii=False, separators=(",", ":")).encode()
    return httpx.request(metodo, url, headers=cabecalhos, content=conteudo, timeout=httpx.Timeout(limite, connect=10.0))


def texto(cfg: dict, para: str, texto_: str) -> Envio:
    return _enviar(cfg, {"messaging_product": "whatsapp", "recipient_type": "individual", "to": para, "type": "text",
                         "text": {"preview_url": True, "body": texto_}})


def modelo(cfg: dict, para: str, nome: str, idioma: str | None = "pt_BR") -> Envio:
    """Modelo aprovado na Meta (para começar conversa ou depois de 24 h). Sem variáveis."""
    return _enviar(cfg, {"messaging_product": "whatsapp", "to": para, "type": "template",
                         "template": {"name": nome, "language": {"code": idioma or "pt_BR"}}})


def conferir(cfg: dict) -> str:
    """Confere o token: devolve o número de exibição ou lança ErroWhatsapp com a mensagem da Meta."""
    try:
        r = _pedir("GET", f"{_base()}/{cfg.get('phoneNumberId')}?fields=display_phone_number,verified_name",
                   token=cfg.get("token") or "", limite=15.0)
        j = _json(r.text)
    except Exception as e:  # noqa: BLE001
        raise ErroWhatsapp(f"Sem resposta da Meta: {e}") from None
    if r.status_code >= 300:
        raise ErroWhatsapp(_erro_da(j, r.status_code))
    nome = j.get("verified_name")
    return _texto(j.get("display_phone_number"), "") + ("" if nome is None else f" · {_texto(nome, '')}")


def _enviar(cfg: dict, corpo: dict) -> Envio:
    try:
        r = _pedir("POST", f"{_base()}/{cfg.get('phoneNumberId')}/messages", token=cfg.get("token") or "", corpo=corpo)
        j = _json(r.text if r.text and r.text.strip() else "{}")
        if r.status_code >= 300:
            return Envio(None, _erro_da(j, r.status_code))
        msgs = j.get("messages")
        primeira = msgs[0] if isinstance(msgs, list) and msgs and isinstance(msgs[0], dict) else {}
        return Envio(_texto(primeira.get("id"), None), None)
    except Exception as e:  # noqa: BLE001
        return Envio(None, f"Sem resposta da Meta: {e}")


def _json(s: str) -> dict:
    j = json.loads(s)
    return j if isinstance(j, dict) else {}


def _no(j, *caminho):
    """Caminha pelo JSON sem quebrar quando falta um pedaço (o `path()` do Jackson). Índice inteiro = posição na lista."""
    for p in caminho:
        if isinstance(p, int):
            j = j[p] if isinstance(j, list) and len(j) > p else None
        else:
            j = j.get(p) if isinstance(j, dict) else None
    return j


def _texto(v, padrao: str | None) -> str | None:
    """Valor simples como texto (o `asText(padrao)` do Jackson): objeto, lista ou ausente vira o padrão."""
    if v is None or isinstance(v, (dict, list)):
        return padrao
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def _inteiro(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _erro_da(j: dict, status: int) -> str:
    e = _no(j, "error")
    codigo = _inteiro(_no(e, "code"))
    if codigo in (131047, 470):
        return "Passaram 24 h desde a última mensagem do cliente: a Meta só deixa enviar um modelo aprovado."
    if codigo == 190 or status == 401:
        return "Token do WhatsApp inválido ou vencido. Atualize em Configurações."
    m = _texto(_no(e, "error_data", "details"), _texto(_no(e, "message"), f"erro {status}"))
    return m[:280]


def assinatura_valida(app_secret: str | None, corpo: bytes, cabecalho: str | None) -> bool:
    """Confere a assinatura do webhook (X-Hub-Signature-256: sha256=HMAC do corpo com o App Secret).
    Sem App Secret cadastrado não dá para conferir: a mensagem é RECUSADA (como no webhook das lojas)."""
    if app_secret is None or not app_secret.strip():
        return False
    if cabecalho is None or not cabecalho.startswith("sha256="):
        return False
    esperado = hmac.new(app_secret.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado.encode(), cabecalho[7:].lower().encode())


def _legenda(n) -> str:
    c = _texto(_no(n, "caption"), "")
    return f" {c}" if c else ""


def _texto_da_mensagem(m: dict) -> str:
    tipo = _texto(m.get("type"), "")
    if tipo == "text":
        return _texto(_no(m, "text", "body"), "")
    if tipo == "button":
        return _texto(_no(m, "button", "text"), "")
    if tipo == "interactive":
        return _texto(_no(m, "interactive", "button_reply", "title"),
                      _texto(_no(m, "interactive", "list_reply", "title"), "[resposta]"))
    if tipo == "image":
        return "[imagem]" + _legenda(m.get("image"))
    if tipo == "document":
        return "[documento]" + _legenda(m.get("document"))
    if tipo == "audio":
        return "[áudio]"
    if tipo == "video":
        return "[vídeo]" + _legenda(m.get("video"))
    if tipo == "location":
        return "[localização]"
    if tipo == "sticker":
        return "[figurinha]"
    return f"[{tipo}]"


def _lista(v) -> list:
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def ler(corpo: bytes | str) -> Evento:
    """Tira do JSON da Meta as mensagens recebidas e as mudanças de status. Corpo inválido: nada a fazer."""
    ev = Evento()
    try:
        raiz = json.loads(corpo)
        for entry in _lista(_no(raiz, "entry")):
            for change in _lista(entry.get("changes")):
                v = change.get("value")
                nomes = {_texto(c.get("wa_id"), ""): _texto(_no(c, "profile", "name"), None) for c in _lista(_no(v, "contacts"))}
                for m in _lista(_no(v, "messages")):
                    de = _texto(m.get("from"), "")
                    ev.mensagens.append(Recebida(de, nomes.get(de), _texto(m.get("id"), ""), _texto_da_mensagem(m),
                                                 _inteiro(m.get("timestamp"))))
                for s in _lista(_no(v, "statuses")):
                    ev.status.append(StatusMudou(_texto(s.get("id"), ""), _texto(s.get("status"), ""),
                                                 _texto(_no(s, "errors", 0, "title"), None)))
    except Exception:  # noqa: BLE001
        pass
    return ev
