"""Canais (admin), mensagens (todos) e o webhook público do WhatsApp."""
import hmac

from anyio import from_thread
from fastapi import Query, Request
from starlette.responses import PlainTextResponse, Response

from vantia.modelos import CanalTipo
from vantia.modulos.canal import servico, whatsapp
from vantia.modulos.plano.servico import Modulo, liberado
from vantia.nucleo.acesso import eu
from vantia.nucleo.comum import Req
from vantia.nucleo.db import como_empresa, como_sistema
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

canais = Rotas("/api/canais", papeis=("ADMIN",))
mensagens = Rotas("/api/mensagens")
publico = Rotas("/api/publico/whatsapp", acesso="publico", etiqueta="whatsapp")


class WhatsappReq(Req):
    phone_number_id: str | None = None
    token: str | None = None
    app_secret: str | None = None
    verify_token: str | None = None
    numero: str | None = None


class EmailReq(Req):
    modo: str | None = None
    host: str | None = None
    porta: int | None = None
    usuario: str | None = None
    senha: str | None = None
    remetente: str | None = None
    tls: bool | None = None
    nome_remetente: str | None = None


class EnviarReq(Req):
    canal: str | None = None
    para: str | None = None
    contato_id: int | None = None
    organizacao_id: int | None = None
    oportunidade_id: int | None = None
    assunto: str | None = None
    texto: str | None = None
    modelo_meta: str | None = None


class VincularReq(Req):
    canal: str | None = None
    numero: str | None = None
    contato_id: int | None = None


def _tipo(valor: str | None) -> CanalTipo | None:
    """Canal desconhecido é requisição malformada (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return CanalTipo[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


# ---------- configuração (admin) ----------


@canais.get("")
def listar():
    return servico.listar()


@canais.put("/whatsapp")
def salvar_whatsapp(r: WhatsappReq):
    return servico.salvar_whatsapp(r)


@canais.put("/email")
def salvar_email(r: EmailReq):
    return servico.salvar_email(r)


@canais.delete("/{tipo}")
def desligar(tipo: str):
    servico.desligar(_tipo(tipo))


@canais.post("/{tipo}/testar")
def testar(tipo: str):
    """WhatsApp: confere o token na Meta. E-mail: manda um e-mail de teste para quem clicou."""
    return servico.testar(_tipo(tipo))


# ---------- mensagens (todos) ----------


@mensagens.get("/estado")
def estado():
    # Sem o módulo no plano, os canais aparecem desligados (a tela volta para wa.me/mailto).
    if not liberado(eu().empresa_id).tem(Modulo.WHATSAPP):
        return {"whatsapp": False, "email": False}
    return servico.estado()


@mensagens.post("")
def enviar(r: EnviarReq):
    r.canal = _tipo(r.canal)
    return servico.enviar(r)


@mensagens.get("/conversas")
def conversas():
    return servico.conversas()


@mensagens.get("/conversa")
def conversa(canal: str, numero: str):
    return servico.conversa(_tipo(canal), numero)


@mensagens.post("/vincular")
def vincular(r: VincularReq):
    tipo = _tipo(r.canal)
    if tipo is None:
        raise invalido("Dados inválidos.")
    servico.vincular(tipo, r.numero, r.contato_id)


# ---------- webhook público do WhatsApp (Meta) ----------


def _canal_da_chave(chave: str):
    with como_sistema():
        return servico.por_chave(chave)


@publico.get("/{chave}")
def verificar(chave: str, modo: str | None = Query(None, alias="hub.mode"), token: str | None = Query(None, alias="hub.verify_token"),
              desafio: str | None = Query(None, alias="hub.challenge")):
    """Verificação do webhook: a Meta manda o verify token e espera o challenge de volta."""
    c = _canal_da_chave(chave)
    if c is None:
        return Response(status_code=404)
    cfg = servico.whatsapp_de(c) if c.tipo == CanalTipo.WHATSAPP else None
    if (modo == "subscribe" and cfg is not None and cfg.get("verifyToken") is not None and token is not None
            and hmac.compare_digest(str(cfg["verifyToken"]).encode(), token.encode())):
        return PlainTextResponse(desafio or "")
    return PlainTextResponse("verify token não confere", status_code=403)


@publico.post("/{chave}")
def receber(chave: str, requisicao_http: Request):
    # A assinatura é do corpo exato que chegou: lemos os bytes crus (a rota roda numa thread; o corpo vem do laço assíncrono).
    corpo = from_thread.run(requisicao_http.body)
    c = _canal_da_chave(chave)
    if c is None or c.tipo != CanalTipo.WHATSAPP:
        return Response(status_code=404)
    cfg = servico.whatsapp_de(c)
    if cfg is None or not whatsapp.assinatura_valida(cfg.get("appSecret"), corpo, requisicao_http.headers.get("x-hub-signature-256")):
        return Response(status_code=401)
    ev = whatsapp.ler(corpo)
    empresa = c.empresa_id
    with como_empresa(empresa):
        novas = servico.receber(ev, empresa)
    if novas:
        # Só depois de gravadas (transação confirmada) as mensagens viram aviso no celular.
        from vantia.modulos.push.servico import mensagem_recebida

        with como_empresa(empresa):
            for m in novas:
                mensagem_recebida(m)
