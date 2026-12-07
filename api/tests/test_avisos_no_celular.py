"""Avisos no aparelho: criptografia Web Push conferida decifrando como o navegador faria."""
import base64
import datetime as dt
import json
import os
import time

import jwt
import pytest
from apoio_conversas import MetaFalsa, PushFalso, assinar, decifrar
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import text

from vantia.modulos.canal import whatsapp
from vantia.modulos.push import servico as push
from vantia.modulos.push import webpush
from vantia.nucleo.db import como_sistema


@pytest.fixture()
def servico_de_push(monkeypatch):
    p = PushFalso()
    monkeypatch.setattr(push, "_postar", p)
    return p


def _jwt_do(cabecalho: str) -> str:
    return cabecalho[len("vapid t="):cabecalho.index(", k=")]


def test_criptografia_e_vapid():
    aparelho = webpush.gerar()
    auth = os.urandom(16)
    corpo = webpush.cifrar('{"titulo":"Olá"}'.encode(), aparelho.publica_bruta(), auth)
    assert decifrar(corpo, aparelho, auth) == '{"titulo":"Olá"}'

    vapid = webpush.gerar()
    cab = webpush.vapid("https://fcm.googleapis.com/fcm/send/abc", vapid, "mailto:suporte@vantia.tech")
    t = _jwt_do(cab)
    c = jwt.decode(t, vapid.publica, algorithms=["ES256"], audience="https://fcm.googleapis.com")
    carga = json.loads(base64.urlsafe_b64decode(t.split(".")[1] + "=="))
    assert carga["aud"] == "https://fcm.googleapis.com"  # texto, não lista (exigência do VAPID)
    assert c["sub"] == "mailto:suporte@vantia.tech"
    assert cab.endswith("k=" + vapid.publica_base64())
    # Guardar e carregar as chaves dá as mesmas.
    volta = webpush.carregar(webpush.privada_texto(vapid), vapid.publica_base64())
    assert volta.publica_base64() == vapid.publica_base64()


def test_chave_guardada_no_formato_do_sistema_anterior_continua_valendo():
    """O Java guardava a privada em PKCS#8 (DER) em base64 comum e a pública bruta (65 bytes) em base64url."""
    k = ec.generate_private_key(ec.SECP256R1())
    pkcs8 = base64.b64encode(k.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                             serialization.NoEncryption())).decode()
    publica = base64.urlsafe_b64encode(k.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)).decode().rstrip("=")
    c = webpush.carregar(pkcs8, publica)
    assert c.publica_base64() == publica and len(publica) == 87
    cab = webpush.vapid("https://updates.push.services.mozilla.com/wpush/v2/abc", c, "mailto:x@y.z")
    jwt.decode(_jwt_do(cab), k.public_key(), algorithms=["ES256"], audience="https://updates.push.services.mozilla.com")
    with pytest.raises(RuntimeError):
        webpush.carregar("bobagem", publica)


def test_aviso_de_teste_e_de_tarefa(conta, nova_conta, servico_de_push):
    a = conta
    est = a.get("/api/push").json()
    assert len(est["chave"]) == 87  # 65 bytes em base64url
    assert est["aparelhos"] == 0
    with como_sistema() as s:
        guardada = s.execute(text("select valor from plataforma_config where nome = 'vapid_publica'")).scalar_one()
    assert guardada == est["chave"]

    aparelho = webpush.gerar()
    auth = os.urandom(16)
    endpoint = f"https://push.teste/push/{a.empresa_id}"
    insc = {"endpoint": endpoint, "keys": {"p256dh": aparelho.publica_base64(), "auth": webpush.b64(auth)}, "aparelho": "Teste"}
    assert a.post("/api/push/inscricoes", {"endpoint": "http://malicioso.com/x", "keys": {"p256dh": "x", "auth": "y"}}).status_code == 400
    assert a.post("/api/push/inscricoes", {"endpoint": endpoint, "keys": {"p256dh": "x", "auth": "y"}}).status_code == 400
    assert a.post("/api/push/inscricoes", {"endpoint": endpoint, "keys": {"auth": "y"}}).json()["erro"] == "Inscrição de aviso inválida."
    assert a.post("/api/push/inscricoes", insc).status_code == 200
    assert a.post("/api/push/inscricoes", insc).status_code == 200  # de novo não duplica
    assert a.get("/api/push").json()["aparelhos"] == 1

    assert a.post("/api/push/teste").json()["aparelhos"] == 1
    r = servico_de_push.esperar(f"/push/{a.empresa_id}")
    assert r[1]["Content-Encoding"] == "aes128gcm" and r[1]["TTL"] == "86400"
    assert r[1]["Authorization"].startswith("vapid t=") and ", k=" + est["chave"] in r[1]["Authorization"]
    aviso = json.loads(decifrar(r[2], aparelho, auth))
    assert "Avisos ligados neste aparelho" in aviso["corpo"] and set(aviso) == {"titulo", "corpo", "link", "tag"}
    assert push.ultimo_para(a.usuario_id).tag == "teste"
    servico_de_push.recebidos.clear()

    # Tarefa daqui a 5 minutos: o lembrete sai uma vez só.
    prazo = (dt.datetime.now() + dt.timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S")
    assert a.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Ligar para a Padaria Central", "prazo": prazo}).status_code == 201
    push.lembrar_tarefas()
    push.lembrar_tarefas()
    t = servico_de_push.esperar(f"/push/{a.empresa_id}")
    texto_ = decifrar(t[2], aparelho, auth)
    assert "Ligar para a Padaria Central" in texto_ and "Tarefa às" in texto_
    time.sleep(0.3)
    assert len(servico_de_push.recebidos) == 1
    with como_sistema() as s:
        ev = s.execute(text("select dados, usuarios from eventos where empresa_id = :e and tipo = 'notificacao.criada' order by id desc limit 1"),
                       {"e": a.empresa_id}).mappings().one()
    assert ev["usuarios"] == [a.usuario_id] and ev["dados"]["tag"].startswith("tarefa-")

    # Aparelho que cancelou (410) sai da lista.
    velho = {"endpoint": f"https://push.teste/sumiu/{a.empresa_id}", "keys": {"p256dh": aparelho.publica_base64(), "auth": webpush.b64(auth)}}
    a.post("/api/push/inscricoes", velho)
    assert a.get("/api/push").json()["aparelhos"] == 2
    a.post("/api/push/teste")
    for _ in range(60):
        if a.get("/api/push").json()["aparelhos"] == 1:
            break
        time.sleep(0.05)
    assert a.get("/api/push").json()["aparelhos"] == 1

    # O mesmo aparelho passa para outra pessoa (até de outra empresa) ao se inscrever de novo; remover só tira o próprio.
    b = nova_conta()
    assert b.get("/api/push").json() == {"chave": est["chave"], "aparelhos": 0}
    assert b.post("/api/push/inscricoes/remover", {"endpoint": endpoint}).status_code == 200
    assert a.get("/api/push").json()["aparelhos"] == 1
    assert b.post("/api/push/inscricoes", insc).status_code == 200
    assert a.get("/api/push").json()["aparelhos"] == 0 and b.get("/api/push").json()["aparelhos"] == 1
    assert b.post("/api/push/inscricoes/remover", {"endpoint": endpoint}).status_code == 200
    assert b.get("/api/push").json()["aparelhos"] == 0


def test_mensagem_de_cliente_avisa_o_dono_ou_a_gestao(cliente, conta, servico_de_push, monkeypatch):
    monkeypatch.setattr(whatsapp, "_pedir", MetaFalsa())
    a = conta
    g = a.novo_usuario("GESTOR")
    v = a.novo_usuario("VENDEDOR")
    aparelho = webpush.gerar()
    auth = os.urandom(16)
    do = {}
    for nome, p in (("a", a), ("g", g), ("v", v)):
        do[nome] = f"https://push.teste/zap/{a.empresa_id}/{nome}"
        assert p.post("/api/push/inscricoes", {"endpoint": do[nome], "keys": {"p256dh": aparelho.publica_base64(),
                                                                              "auth": webpush.b64(auth)}}).status_code == 200
    cfg = a.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "tok-1234", "appSecret": "s3"}).json()
    path = cfg["webhookUrl"][cfg["webhookUrl"].index("/api/"):]

    def chega(de, id_, texto_):
        corpo = json.dumps({"entry": [{"changes": [{"value": {"messages": [{"from": de, "id": id_, "type": "text", "text": {"body": texto_}}]}}]}]})
        assert cliente.post(path, content=corpo.encode(), headers={"X-Hub-Signature-256": assinar("s3", corpo)}).status_code == 200

    # Número sem dono: administrador e gestor recebem; o vendedor não.
    chega("5531955554444", f"wamid.A{a.empresa_id}", "Tem alguém aí?")
    time.sleep(0.5)
    assert sorted(r[0] for r in servico_de_push.recebidos) == sorted([do["a"], do["g"]])
    aviso = json.loads(decifrar(servico_de_push.recebidos[0][2], aparelho, auth))
    assert aviso == {"titulo": "+5531955554444 (WhatsApp)", "corpo": "Tem alguém aí?", "link": "#/conversas/WHATSAPP/5531955554444",
                     "tag": "msg-#/conversas/WHATSAPP/5531955554444"}
    servico_de_push.recebidos.clear()

    # O vendedor responde: vira o dono, e a próxima mensagem avisa só ele.
    assert v.post("/api/mensagens", {"canal": "WHATSAPP", "para": "5531955554444", "texto": "Oi, sou o vendedor"}).json()["status"] == "ENVIADA"
    chega("5531955554444", f"wamid.B{a.empresa_id}", "Ótimo")
    time.sleep(0.5)
    assert [r[0] for r in servico_de_push.recebidos] == [do["v"]]
    with como_sistema() as s:
        ev = s.execute(text("select tipo, responsavel_id, dados from eventos where empresa_id = :e and tipo like 'mensagem.%' order by id"),
                       {"e": a.empresa_id}).mappings().all()
    assert [(e["tipo"], e["responsavel_id"]) for e in ev] == [("mensagem.recebida", None), ("mensagem.enviada", v.id), ("mensagem.recebida", v.id)]
    assert ev[2]["dados"]["numero"] == "5531955554444" and ev[2]["dados"]["texto"] == "Ótimo"
