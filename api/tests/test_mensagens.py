"""WhatsApp (API da Meta trocada por uma de mentira) e e-mail pelo Vantia; modelos de mensagem."""
import pytest
from apoio_conversas import MetaFalsa, assinar

from vantia.modulos.canal import telefones, whatsapp
from vantia.modulos.canal.servico import canonico
from vantia.modulos.comum import email as correio


@pytest.fixture()
def meta(monkeypatch):
    m = MetaFalsa()
    monkeypatch.setattr(whatsapp, "_pedir", m)
    return m


def _webhook(cliente, url, corpo, assinatura=None):
    h = {"Content-Type": "application/json"}
    if assinatura is not None:
        h["X-Hub-Signature-256"] = assinatura
    return cliente.post(url, content=corpo.encode(), headers=h).status_code


def _conversa(pessoa, canal, numero):
    return pessoa.get("/api/mensagens/conversa", params={"canal": canal, "numero": numero})


def test_whatsapp_de_ida_e_volta(cliente, conta, nova_conta, meta):
    a = conta
    v = a.novo_usuario("VENDEDOR")
    assert a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "11988887777", "texto": "oi"}).status_code == 409
    assert v.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "x"}).status_code == 403
    assert a.put("/api/canais/whatsapp", {"phoneNumberId": "abc", "token": "x"}).status_code == 400
    assert a.put("/api/canais/whatsapp", {"phoneNumberId": "123456"}).json()["erro"] == "Informe o token de acesso permanente."
    assert a.get("/api/mensagens/estado").json() == {"whatsapp": False, "email": False}

    cfg = a.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "tok-secreto-1234",
                                         "appSecret": "segredo-do-app", "numero": "(11) 4000-0000"}).json()
    webhook_url, verify = cfg["webhookUrl"], cfg["verifyToken"]
    assert "/api/publico/whatsapp/" in webhook_url
    canais = a.get("/api/canais").text
    assert "tok-secreto-1234" not in canais and "••••1234" in canais
    assert a.get("/api/mensagens/estado").json() == {"whatsapp": True, "email": False}
    # Salvar de novo sem o token mantém o antigo (e o verify token não muda).
    de_novo = a.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "", "numero": "(11) 4000-0000"}).json()
    assert de_novo["verifyToken"] == verify and de_novo["dados"]["appSecretFinal"] == "••••-app"
    assert "Loja Teste" in a.post("/api/canais/WHATSAPP/testar").json()["resultado"]
    assert "Bearer tok-secreto-1234" in meta.pedidos[-1]
    assert a.post("/api/canais/TELEGRAMA/testar").status_code == 400

    contato = a.post("/api/contatos", {"nome": "Maria Cliente", "celular": "(11) 98888-7777"}).json()["id"]
    env = a.post("/api/mensagens", {"canal": "WHATSAPP", "contatoId": contato, "texto": "Olá Maria!"}).json()
    assert env["status"] == "ENVIADA" and env["numero"] == "5511988887777"
    assert env["contato"]["nome"] == "Maria Cliente" and env["usuario"]["id"] == a.usuario_id
    assert "/123456/messages" in meta.pedidos[-1] and '"to":"5511988887777"' in meta.pedidos[-1] and "Olá Maria!" in meta.pedidos[-1]
    wamid = f"wamid.TESTE{len(meta.pedidos)}"

    # Fora da janela de 24 h a Meta recusa: fica registrado como falha, com explicação.
    falha = a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "(11) 91111-2222", "texto": "oi"}).json()
    assert falha["status"] == "FALHOU" and "24 h" in falha["erro"]
    curto = a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "123", "texto": "oi"})
    assert curto.status_code == 400 and curto.json()["erro"] == "Telefone inválido para WhatsApp. Use DDD + número."
    assert a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "11988887777", "texto": " "}).json()["erro"] == "Escreva a mensagem."
    assert a.post("/api/mensagens", {"texto": "oi"}).json()["erro"] == "Escolha WhatsApp ou e-mail."
    assert a.post("/api/mensagens", {"canal": "POMBO", "texto": "oi"}).status_code == 400

    # Webhook: verificação e recebimento (o número chega sem o 9, como às vezes a Meta manda).
    path = webhook_url[webhook_url.index("/api/"):]
    r = cliente.get(path, params={"hub.mode": "subscribe", "hub.verify_token": verify, "hub.challenge": "abc123"})
    assert r.status_code == 200 and r.text == "abc123" and r.headers["content-type"].startswith("text/plain")
    assert cliente.get(path, params={"hub.mode": "subscribe", "hub.verify_token": "errado", "hub.challenge": "x"}).status_code == 403
    assert cliente.get("/api/publico/whatsapp/nao-existe", params={"hub.mode": "subscribe"}).status_code == 404
    recebido = ('{"entry":[{"changes":[{"value":{"contacts":[{"wa_id":"551188887777","profile":{"name":"Maria"}}],'
                '"messages":[{"from":"551188887777","id":"wamid.IN1","timestamp":"1700000000","type":"text","text":{"body":"Quero o plano anual"}}],'
                '"statuses":[{"id":"%s","status":"delivered"}]}}]}]}' % wamid)
    assert _webhook(cliente, path, recebido) == 401
    assert _webhook(cliente, path, recebido, "sha256=00") == 401
    assert _webhook(cliente, path, recebido, assinar("segredo-do-app", recebido)) == 200
    assert _webhook(cliente, path, recebido, assinar("segredo-do-app", recebido)) == 200  # reenvio não duplica
    assert _webhook(cliente, "/api/publico/whatsapp/nao-existe", recebido) == 404

    maria = next(c for c in a.get("/api/mensagens/conversas").json() if c["numero"] == "5511988887777")
    assert maria["contato"]["nome"] == "Maria Cliente"
    assert maria["naoLidas"] == 1
    assert maria["ultimoTexto"] == "Quero o plano anual" and maria["ultimaDirecao"] == "RECEBIDA"
    assert maria["responsavel"]["id"] == a.usuario_id  # dono = quem mandou a última mensagem para o número
    sino = a.get("/api/notificacoes").text
    assert "MENSAGEM" in sino and "Quero o plano anual" in sino
    # O vendedor não vê a conversa do administrador.
    assert "5511988887777" not in v.get("/api/mensagens/conversas").text
    assert _conversa(v, "WHATSAPP", "11988887777").json()["mensagens"] == []

    thread = _conversa(a, "WHATSAPP", "11988887777").json()
    assert len(thread["mensagens"]) == 2
    assert thread["mensagens"][0]["status"] == "ENTREGUE"
    assert thread["podeTextoLivre"] is True  # cliente escreveu agora: janela de 24 h aberta
    assert thread["nome"] == "Maria Cliente"
    assert a.get("/api/mensagens/conversas").json()[0]["naoLidas"] == 0
    assert "Quero o plano anual" not in a.get("/api/notificacoes").text

    # Outra empresa não vê nada disto, e o contato da A não serve para ela.
    b = nova_conta()
    assert b.get("/api/mensagens/conversas").json() == []
    assert _conversa(b, "WHATSAPP", "11988887777").json()["mensagens"] == []
    assert b.get("/api/canais").json()["WHATSAPP"]["configurado"] is False
    assert b.post("/api/mensagens/vincular", {"canal": "WHATSAPP", "numero": "11988887777", "contatoId": contato}).status_code == 400

    # Desligar o canal: volta a responder 409.
    assert a.delete("/api/canais/WHATSAPP").status_code == 200
    assert a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "11988887777", "texto": "oi"}).status_code == 409


def test_numero_desconhecido_vai_para_a_gestao_e_pode_ser_vinculado(cliente, conta, meta):
    a = conta
    v = a.novo_usuario("VENDEDOR")
    # Sem App Secret não dá para conferir as mensagens recebidas: o canal nem é salvo.
    r = a.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "tok-secreto-1234"})
    assert r.status_code == 400 and "App Secret" in r.json()["erro"]
    cfg = a.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "tok-secreto-1234", "appSecret": "seg-2"}).json()
    assert cfg["dados"]["faltaAppSecret"] is False
    path = cfg["webhookUrl"][cfg["webhookUrl"].index("/api/"):]
    corpo = ('{"entry":[{"changes":[{"value":{"contacts":[{"wa_id":"5521977776666","profile":{"name":"Zé"}}],'
             '"messages":[{"from":"5521977776666","id":"wamid.X1","type":"image","image":{"caption":"olha"}}]}}]}]}')
    assert _webhook(cliente, path, corpo) == 401  # sem assinatura não entra
    assert _webhook(cliente, path, corpo, assinar("seg-2", corpo)) == 200
    assert _webhook(cliente, path, "isto não é json", assinar("seg-2", "isto não é json")) == 200
    c = a.get("/api/mensagens/conversas").json()[0]
    assert c["nome"] == "Zé" and c["contato"] is None and c["responsavel"] is None and c["ultimoTexto"] == "[imagem] olha"
    # Sem dono: aparece para todos na lista, mas só a gestão recebe no sino.
    assert "5521977776666" in v.get("/api/mensagens/conversas").text
    assert "[imagem] olha" in a.get("/api/notificacoes").text
    assert "[imagem] olha" not in v.get("/api/notificacoes").text

    contato = a.post("/api/contatos", {"nome": "José da Silva"}).json()["id"]
    assert a.post("/api/mensagens/vincular", {"canal": "WHATSAPP", "numero": "5521977776666", "contatoId": contato}).status_code == 200
    t = _conversa(a, "WHATSAPP", "5521977776666").json()
    assert t["contato"]["id"] == contato and t["nome"] == "José da Silva"
    # Modelo aprovado da Meta (para falar fora da janela de 24 h).
    m = a.post("/api/mensagens", {"canal": "WHATSAPP", "para": "5521977776666", "modeloMeta": "boas_vindas"}).json()
    assert m["texto"] == "[modelo boas_vindas]" and '"type":"template"' in meta.pedidos[-1]


def test_email_pelo_vantia(conta):
    a = conta
    assert a.post("/api/mensagens", {"canal": "EMAIL", "para": "c@x.com", "texto": "oi"}).status_code == 409
    a.put("/api/canais/email", {"modo": "VANTIA", "nomeRemetente": "Comercial MailCo"})
    assert a.post("/api/mensagens", {"canal": "EMAIL", "para": "invalido", "texto": "oi"}).status_code == 400
    m = a.post("/api/mensagens", {"canal": "EMAIL", "para": "Cliente@Empresa.com", "assunto": "Proposta", "texto": "Segue a proposta."}).json()
    assert m["status"] == "SIMULADA"
    assert m["numero"] == "cliente@empresa.com"
    s = next(x for x in correio.simulados() if x.email.para == "Cliente@Empresa.com")
    assert s.email.responder_para == a.email
    assert s.email.nome_remetente == "Comercial MailCo"
    assert a.put("/api/canais/email", {"modo": "PROPRIO", "host": ""}).status_code == 400
    assert "ficou só no registro" in a.post("/api/canais/EMAIL/testar").json()["resultado"]
    dados = a.get("/api/canais").json()["EMAIL"]
    assert dados["ativo"] is True and dados["dados"]["modo"] == "VANTIA" and dados["dados"]["nomeRemetente"] == "Comercial MailCo"
    assert _conversa(a, "EMAIL", "CLIENTE@empresa.com").json()["podeTextoLivre"] is True


def test_modelos_de_mensagem(conta, nova_conta):
    a = conta
    v = a.novo_usuario("VENDEDOR")
    assert a.post("/api/modelos", {"nome": "x", "corpo": "y"}).json()["erro"] == "Escolha o canal."
    assert a.post("/api/modelos", {"canal": "EMAIL", "corpo": "y"}).json()["erro"] == "Dê um nome ao modelo."
    assert a.post("/api/modelos", {"canal": "EMAIL", "nome": "x"}).json()["erro"] == "Escreva a mensagem."
    assert a.post("/api/modelos", {"canal": "FAX", "nome": "x", "corpo": "y"}).status_code == 400
    assert v.post("/api/modelos", {"canal": "EMAIL", "nome": "x", "corpo": "y"}).status_code == 403
    r = a.post("/api/modelos", {"canal": "EMAIL", "nome": " Boas-vindas ", "assunto": "Olá", "corpo": " Oi {primeiro_nome} "})
    assert r.status_code == 201
    m = r.json()
    assert m == {"id": m["id"], "canal": "EMAIL", "nome": "Boas-vindas", "assunto": "Olá", "corpo": "Oi {primeiro_nome}"}
    w = a.post("/api/modelos", {"canal": "WHATSAPP", "nome": "Zap", "assunto": "não vale", "corpo": "Oi"}).json()
    assert w["assunto"] is None
    assert sorted(x["nome"] for x in v.get("/api/modelos").json()) == ["Boas-vindas", "Zap"]
    assert a.put(f"/api/modelos/{m['id']}", {"canal": "EMAIL", "nome": "Novo", "corpo": "Texto"}).json()["nome"] == "Novo"
    b = nova_conta()
    assert b.get("/api/modelos").json() == []
    assert b.put(f"/api/modelos/{m['id']}", {"canal": "EMAIL", "nome": "Novo", "corpo": "Texto"}).status_code == 404
    assert b.delete(f"/api/modelos/{m['id']}").status_code == 404
    assert v.delete(f"/api/modelos/{m['id']}").status_code == 403
    assert a.delete(f"/api/modelos/{m['id']}").status_code == 204
    assert a.delete(f"/api/modelos/{m['id']}").status_code == 404
    assert [x["nome"] for x in a.get("/api/modelos").json()] == ["Zap"]


def test_telefones_e_leitura_do_webhook():
    assert telefones.para_whatsapp("(011) 98888-7777") == "5511988887777"
    assert telefones.mesmo("551188887777", "(11) 98888-7777") and not telefones.mesmo("1188887777", "2188887777")
    assert telefones.final8("+55 11 98888-7777") == "88887777"
    assert canonico("WHATSAPP", "551188887777") == "5511988887777"
    assert canonico("WHATSAPP", "551133334444") == "551133334444"  # fixo não ganha o 9
    # Sem App Secret não há como conferir: recusa.
    assert not whatsapp.assinatura_valida(None, b"x", None) and not whatsapp.assinatura_valida("s", b"x", "md5=1")
    ev = whatsapp.ler('{"entry":[{"changes":[{"value":{"messages":[{"from":"1","id":"a","type":"interactive",'
                      '"interactive":{"list_reply":{"title":"Opção 2"}}},{"from":"1","id":"b","type":"reaction"}],'
                      '"statuses":[{"id":"z","status":"failed","errors":[{"title":"Bloqueado"}]}]}}]}]}')
    assert [m.texto for m in ev.mensagens] == ["Opção 2", "[reaction]"]
    assert ev.status[0].erro == "Bloqueado"
