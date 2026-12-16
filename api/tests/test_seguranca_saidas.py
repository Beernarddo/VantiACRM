"""Auditoria de segurança: chamadas para fora (trava única em vantia/nucleo/rede.py) e entrada de arquivos e dados.

O conftest liga VANTIA_WEBHOOK_REDE_INTERNA=1 para os testes antigos; aqui a fixture `trava` DESLIGA a
variável, que é como fica em produção.
"""
from __future__ import annotations

import io
import logging
import socket
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx
import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import text

from apoio_conversas import assinar
from apoio_integracoes import contar, importar, precisa_de
from vantia.modelos import CanalTipo
from vantia.modulos.canal import servico as canais
from vantia.modulos.canal import whatsapp
from vantia.modulos.comum import email as correio
from vantia.modulos.conexao import servico as conexoes
from vantia.modulos.integracao import planilha_excel
from vantia.modulos.integracao import rotas as rotas_integracao
from vantia.modulos.push import servico as push
from vantia.modulos.push import webpush
from vantia.modulos.webhooks import servico as webhooks
from vantia.nucleo import rede
from vantia.nucleo.db import como_empresa, como_sistema
from vantia.nucleo.erros import NegocioException


@pytest.fixture
def trava(monkeypatch):
    """Como em produção: rede interna bloqueada."""
    monkeypatch.delenv("VANTIA_WEBHOOK_REDE_INTERNA", raising=False)


INTERNOS = ["127.0.0.1", "10.0.0.5", "172.17.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1", "100.100.100.200", "0.0.0.0",
            "::1", "::ffff:127.0.0.1", "::ffff:10.0.0.5", "64:ff9b::7f00:1", "2002:7f00:1::", "fd00::1", "fe80::1", "fe80::1%eth0",
            "224.0.0.1", "240.0.0.1", "198.18.0.1", "não é ip"]


# ---------------------------------------------------------------- a trava (R-24, N-03, R-13)


def test_so_ip_publico_passa():
    for ip in INTERNOS:
        assert not rede.ip_publico(ip), ip
    for ip in ("8.8.8.8", "93.184.216.34", "2001:4860:4860::8888", "::ffff:8.8.8.8"):
        assert rede.ip_publico(ip), ip


def test_endereco_interno_e_recusado_em_todas_as_escritas(trava):
    for url in ("http://127.0.0.1/", "http://localhost:8000/x", "http://100.64.0.1/", "http://100.100.100.200/latest/meta-data/",
                "http://[::1]:9/", "http://2130706433/", "http://0x7f000001/", "http://127.1/", "http://[::ffff:127.0.0.1]/",
                "https://10.0.0.5/x", "http://169.254.169.254/"):
        with pytest.raises(NegocioException) as e:
            rede.conferir_url(url)
        assert e.value.mensagem == rede.MSG_ENDERECO, url
    # Usuário e senha no endereço, esquema estranho e endereço torto: recusados antes de qualquer consulta.
    for url in ("http://usuario:senha@8.8.8.8/", "ftp://8.8.8.8/", "file:///etc/passwd", "gopher://8.8.8.8/", "8.8.8.8", "", None):
        with pytest.raises(NegocioException):
            rede.conferir_url(url)
    with pytest.raises(NegocioException):
        rede.conferir_url("http://8.8.8.8/", so_https=True)
    assert rede.conferir_url("https://8.8.8.8/x").ip == "8.8.8.8"


def _dns_falso(monkeypatch, respostas: dict[str, list[list[str]]]):
    """getaddrinfo de mentira: para cada nome, uma lista de respostas (uma por consulta). IP literal passa direto."""
    consultas: list[str] = []
    original = socket.getaddrinfo

    def falso(host, porta, *a, **kw):
        if host in respostas:
            consultas.append(host)
            fila = respostas[host]
            ips = fila.pop(0) if len(fila) > 1 else fila[0]
            if not ips:
                raise socket.gaierror("nome não existe")
            return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, porta or 0)) for ip in ips]
        return original(host, porta, *a, **kw)

    monkeypatch.setattr(socket, "getaddrinfo", falso)
    return consultas


def test_nome_que_resolve_para_dentro_ou_nao_existe_tem_a_mesma_resposta(trava, monkeypatch):
    _dns_falso(monkeypatch, {"interno.teste": [["10.1.2.3"]], "misto.teste": [["93.184.216.34", "127.0.0.1"]],
                             "sumiu.teste": [[]], "bom.teste": [["93.184.216.34"]]})
    mensagens = set()
    for nome in ("interno.teste", "misto.teste", "sumiu.teste"):
        with pytest.raises(NegocioException) as e:
            rede.conferir_url(f"https://{nome}/x")
        mensagens.add(e.value.mensagem)
    # "não existe" e "é interno" não se distinguem: não dá para descobrir os nomes internos do servidor.
    assert mensagens == {rede.MSG_ENDERECO}
    d = rede.conferir_url("https://bom.teste:8443/x")
    assert (d.host, d.porta, d.ip) == ("bom.teste", 8443, "93.184.216.34")


class _Servidor:
    """Servidor HTTP local para ver o que a trava manda de verdade pela rede."""

    def __init__(self):
        self.pedidos: list[tuple[str, str, str]] = []
        dono = self

        class H(BaseHTTPRequestHandler):
            def _responder(self):
                dono.pedidos.append((self.command, self.path, self.headers.get("Host", "")))
                if self.path == "/redireciona":
                    self.send_response(302)
                    self.send_header("Location", "http://127.0.0.1:1/segredo")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                corpo = b"x" * 5000 if self.path == "/grande" else b'{"ok":true}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            do_GET = do_POST = _responder

            def log_message(self, *a):  # silêncio
                pass

        self.http = HTTPServer(("127.0.0.1", 0), H)
        self.porta = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def fechar(self):
        self.http.shutdown()
        self.http.server_close()


@pytest.fixture
def servidor():
    s = _Servidor()
    yield s
    s.fechar()


def test_conecta_no_ip_conferido_sem_resolver_de_novo_e_sem_seguir_redirecionamento(monkeypatch, servidor):
    """DNS rebinding: a 1ª consulta devolve o IP conferido; a 2ª devolveria outro. Só pode haver UMA consulta,
    e a conexão vai para o IP da primeira, com o nome original no cabeçalho Host."""
    monkeypatch.setenv("VANTIA_WEBHOOK_REDE_INTERNA", "1")  # o servidor de teste é local
    consultas = _dns_falso(monkeypatch, {"rebind.teste": [["127.0.0.1"], ["203.0.113.9"]], "local.teste": [["127.0.0.1"]]})
    r = rede.pedir("GET", f"http://rebind.teste:{servidor.porta}/dados", tempo=5)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert consultas == ["rebind.teste"]
    assert servidor.pedidos == [("GET", "/dados", f"rebind.teste:{servidor.porta}")]

    base = f"http://local.teste:{servidor.porta}"
    r = rede.pedir("POST", base + "/redireciona", conteudo=b"{}", tempo=5)
    assert r.status_code == 302 and len(servidor.pedidos) == 2  # não foi atrás do Location

    # Resposta maior que o teto: corta a leitura em vez de baixar tudo.
    with pytest.raises(rede.RespostaGrande):
        rede.pedir("GET", base + "/grande", tempo=5, max_resposta=1000)
    assert len(rede.pedir("GET", base + "/grande", tempo=5, max_resposta=1000, cortar=True).content) == 1000
    assert rede.pedir("GET", base + "/grande", tempo=5, max_resposta=0).content == b""


def test_com_a_trava_ligada_nada_sai_para_dentro(trava, servidor):
    with pytest.raises(NegocioException):
        rede.pedir("GET", f"http://127.0.0.1:{servidor.porta}/dados")
    assert webhooks._postar(f"http://127.0.0.1:{servidor.porta}/x", "seg", {"evento": "teste.ping"}, 0) == (None, rede.MSG_ENDERECO)
    with pytest.raises(NegocioException):
        conexoes._pedir("GET", f"http://localhost:{servidor.porta}/dados")
    assert servidor.pedidos == []


# ---------------------------------------------------------------- webhooks e conexões pela API


def test_webhook_e_conexao_recusam_rede_interna_e_cgnat(conta, trava):
    precisa_de(conta.c, "/api/webhooks", "/api/conexoes")
    for url in ("http://100.100.100.200/latest/meta-data/", "http://100.64.0.1/", "http://127.0.0.1:8000/", "http://u:s@8.8.8.8/"):
        r = conta.post("/api/webhooks", {"nome": "x", "url": url})
        assert r.status_code == 400, url
        r = conta.post("/api/conexoes", {"nome": "x", "urlBase": url})
        assert r.status_code == 400, url
    assert conta.get("/api/webhooks").json() == [] and conta.get("/api/conexoes").json() == []
    # Com chave ou login, só https (a credencial não passa em claro).
    r = conta.post("/api/conexoes", {"nome": "x", "urlBase": "http://8.8.8.8", "autenticacao": "CABECALHO", "cabecalho": "X-Api-Key", "segredo": "k"})
    assert r.status_code == 400 and "https://" in r.json()["erro"]


def test_caminho_da_busca_so_na_mesma_origem():
    base = "https://crm.cliente.com.br"
    assert conexoes._url(base, "/api/leads?size=500") == base + "/api/leads?size=500"
    assert conexoes._url(base, "api/leads?volta=http://x.com") == base + "/api/leads?volta=http://x.com"
    assert conexoes._url(base, "https://crm.cliente.com.br/api/leads") == "https://crm.cliente.com.br/api/leads"
    assert conexoes._url(base, "https://CRM.cliente.com.br:443/api/leads").endswith("/api/leads")
    for caminho in ("http://crm.cliente.com.br/api/leads",        # mesmo nome, sem TLS
                    "https://crm.cliente.com.br:8000/x",           # mesma máquina, outra porta
                    "http://crm.cliente.com.br:6379/",
                    "https://outro.com.br/api/leads", "HTTP://outro.com.br/x", "//outro.com.br/x" + "", "ftp://crm.cliente.com.br/x"):
        if caminho.startswith("//"):
            assert conexoes._url(base, caminho).startswith(base + "/")  # vira caminho dentro do mesmo sistema
            continue
        with pytest.raises(NegocioException):
            conexoes._url(base, caminho)


class _Outro:
    def __init__(self):
        self.chamadas = 0

    def __call__(self, metodo, url, *, cabecalhos=None, corpo=None):
        if "crm-n15" in url:  # o banco de teste guarda buscas automaticas de outros testes
            self.chamadas += 1
        return httpx.Response(200, json=[{"nome": "Lead da busca"}], request=httpx.Request(metodo, url))


def test_busca_automatica_so_roda_enquanto_quem_criou_for_administrador_ativo(cliente, conta, monkeypatch):
    precisa_de(cliente, "/api/conexoes", "/api/leads")
    outro = _Outro()
    monkeypatch.setattr(conexoes, "_pedir", outro)
    c = conta.post("/api/conexoes", {"nome": "CRM antigo", "urlBase": "https://crm-n15.cliente.com.br"}).json()
    b = conta.post(f"/api/conexoes/{c['id']}/buscas", {"destino": "LEADS", "caminho": "/api/leads", "mapa": {"razaoSocial": "nome"},
                                                       "automatica": True})
    assert b.status_code == 201, b.text
    conexoes.rodar_automaticas()
    assert outro.chamadas == 1
    busca = conta.get("/api/conexoes").json()[0]["buscas"][0]
    assert busca["ultimoOk"] is True

    # Quem criou foi rebaixado: a busca para de rodar (ela grava como administrador) e o motivo fica na tela.
    outro_admin = conta.novo_usuario("ADMIN")
    with como_sistema() as s:
        s.execute(text("update usuarios set papel = 'VENDEDOR' where id = :i"), {"i": conta.usuario_id})
    conexoes.rodar_automaticas()
    assert outro.chamadas == 1
    busca = outro_admin.get("/api/conexoes").json()[0]["buscas"][0]
    assert busca["ultimoOk"] is False and "não é mais administrador" in busca["ultimoResultado"]

    # Desativado: idem.
    with como_sistema() as s:
        s.execute(text("update usuarios set papel = 'ADMIN', ativo = false where id = :i"), {"i": conta.usuario_id})
    conexoes.rodar_automaticas()
    assert outro.chamadas == 1
    assert "foi desativado" in outro_admin.get("/api/conexoes").json()[0]["buscas"][0]["ultimoResultado"]


# ---------------------------------------------------------------- aviso no celular (R-02, N-01)


def _inscricao(endpoint: str) -> dict:
    return {"endpoint": endpoint, "keys": {"p256dh": webpush.gerar().publica_base64(), "auth": webpush.b64(b"0123456789abcdef")}}


def test_push_so_aceita_servico_conhecido_por_https(conta, trava, monkeypatch):
    v = conta.novo_usuario("VENDEDOR")
    for endpoint in ("https://10.0.0.5/x", "https://169.254.169.254/latest", "https://localhost/x", "http://127.0.0.1:8000/x",
                     "https://100.100.100.200/x", "https://example.com/x", "http://fcm.googleapis.com/fcm/send/a",
                     "https://fcm.googleapis.com:8443/fcm/send/a", "https://u:s@fcm.googleapis.com/fcm/send/a",
                     "https://fcm.googleapis.com.malicioso.com/x", "https://xpush.apple.com/x"):
        assert v.post("/api/push/inscricoes", _inscricao(endpoint)).status_code == 400, endpoint
    assert v.get("/api/push").json()["aparelhos"] == 0
    for endpoint in (f"https://fcm.googleapis.com/fcm/send/{v.id}", f"https://updates.push.services.mozilla.com/wpush/v2/{v.id}",
                     f"https://web.push.apple.com/{v.id}", f"https://wns2-by3p.notify.windows.com/w/?token={v.id}"):
        assert v.post("/api/push/inscricoes", _inscricao(endpoint)).status_code == 200, endpoint
    assert v.get("/api/push").json()["aparelhos"] == 4

    # Inscrição antiga (de antes da trava) apontando para dentro: não é chamada e sai da lista.
    chamados = []
    monkeypatch.setattr(push, "_postar", lambda *a: chamados.append(a) or httpx.Response(201))
    velha = _inscricao("https://10.0.0.5/velha")
    with como_sistema() as s:
        id_ = s.execute(text("insert into push_inscricoes (empresa_id, usuario_id, endpoint, p256dh, auth, criado_em) "
                             "values (:e, :u, :ep, :p, :a, now()) returning id"),
                        {"e": conta.empresa_id, "u": v.id, "ep": velha["endpoint"], "p": velha["keys"]["p256dh"],
                         "a": velha["keys"]["auth"]}).scalar_one()
    push._mandar(id_, velha["endpoint"], velha["keys"]["p256dh"], velha["keys"]["auth"], b"{}")
    assert chamados == [] and contar("select count(*) from push_inscricoes where id = :i", i=id_) == 0


def test_envio_do_push_passa_pela_trava(trava, servidor):
    with pytest.raises(NegocioException):
        push._postar(f"http://127.0.0.1:{servidor.porta}/x", b"corpo", {})
    with pytest.raises(NegocioException):
        push._postar(f"https://127.0.0.1:{servidor.porta}/x", b"corpo", {})
    assert servidor.pedidos == []


# ---------------------------------------------------------------- SMTP da empresa (R-23, N-02)


def _smtp(host, porta):
    return {"modo": "PROPRIO", "host": host, "porta": porta, "usuario": "u", "senha": "s", "remetente": "vendas@empresa.com.br"}


def test_smtp_proprio_so_servidor_publico_e_porta_de_email(conta, trava):
    precisa_de(conta.c, "/api/canais")
    for host, porta in (("127.0.0.1", 587), ("10.0.0.5", 25), ("169.254.169.254", 587), ("100.64.0.1", 465), ("localhost", 587),
                        ("8.8.8.8", 5432), ("8.8.8.8", 8000), ("8.8.8.8", 0), ("8.8.8.8/x", 587), ("u@8.8.8.8", 587)):
        r = conta.put("/api/canais/email", _smtp(host, porta))
        assert r.status_code == 400, (host, porta)
    assert conta.get("/api/canais").json()["EMAIL"]["configurado"] is False
    assert conta.put("/api/canais/email", _smtp("8.8.8.8", 587)).status_code == 200


def test_smtp_interno_ja_salvo_nao_conecta_e_o_teste_nao_serve_de_sonda(conta, monkeypatch, servidor):
    precisa_de(conta.c, "/api/canais")
    # Salvo com a rede interna liberada (ou antes da trava existir)...
    monkeypatch.setenv("VANTIA_WEBHOOK_REDE_INTERNA", "1")
    assert conta.put("/api/canais/email", _smtp("127.0.0.1", servidor.porta)).status_code == 200
    # ...com a trava ligada não abre conexão nenhuma, para porta aberta ou fechada, e a resposta é a mesma.
    monkeypatch.delenv("VANTIA_WEBHOOK_REDE_INTERNA")
    conectou = []
    original = socket.create_connection
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: conectou.append(a) or original(*a, **kw))
    respostas = []
    for host, porta in (("127.0.0.1", 587), ("10.0.0.5", 25), ("localhost", 465), ("169.254.169.254", 2525)):
        with pytest.raises(NegocioException) as e:
            correio.enviar(correio.Email("a@b.com", "x", "y"), correio.Smtp(host, porta, None, None, "a@b.com", True))
        respostas.append((e.value.status, e.value.mensagem))
    assert conectou == [] and set(respostas) == {(502, rede.MSG_ENDERECO)}
    # Porta que não é de e-mail (a do servidor local, aberta): recusada sem conectar.
    with pytest.raises(NegocioException):
        correio.enviar(correio.Email("a@b.com", "x", "y"), correio.Smtp("8.8.8.8", servidor.porta, None, None, "a@b.com", True))
    assert conectou == []

    canais._ultimo_teste.clear()
    r = conta.post("/api/canais/EMAIL/testar")
    assert r.status_code == 502 and "127.0.0.1" not in r.text and "refused" not in r.text.lower()
    # Um teste a cada poucos segundos por empresa.
    assert conta.post("/api/canais/EMAIL/testar").status_code == 429


def test_email_simulado_nao_escreve_o_corpo_no_log(monkeypatch):
    escritos = []
    monkeypatch.setattr(correio.log, "info", lambda msg, *a, **kw: escritos.append(msg % a if a else msg))
    assert correio.enviar(correio.Email("alguem@teste.com", "Assunto", "abra https://vantia/#/redefinir/TOKEN-SECRETO-123")) == correio.SIMULADO
    assert any("alguem@teste.com" in x for x in escritos) and not any("TOKEN-SECRETO-123" in x for x in escritos)


# ---------------------------------------------------------------- WhatsApp sem App Secret (R-25, N-16)


def test_whatsapp_sem_app_secret_recusa_o_que_chega(cliente, conta):
    precisa_de(cliente, "/api/canais")
    assert whatsapp.assinatura_valida(None, b"{}", None) is False
    assert whatsapp.assinatura_valida("  ", b"{}", "sha256=00") is False
    cfg = conta.put("/api/canais/whatsapp", {"phoneNumberId": "123456", "token": "tok-secreto-1234", "appSecret": "seg"}).json()
    # Canal antigo, salvo quando o App Secret era opcional.
    with como_empresa(conta.empresa_id):
        c = canais._do_tipo(CanalTipo.WHATSAPP)
        antigo = canais.whatsapp_de(c)
        antigo["appSecret"] = None
        canais._gravar(c, antigo)
    assert conta.get("/api/canais").json()["WHATSAPP"]["dados"]["faltaAppSecret"] is True
    path = cfg["webhookUrl"][cfg["webhookUrl"].index("/api/"):]
    corpo = '{"entry":[{"changes":[{"value":{"messages":[{"from":"5521977776666","id":"wamid.FORJADA","type":"text","text":{"body":"oi"}}]}}]}]}'
    for assinatura in (None, "sha256=00", assinar("", corpo), assinar("seg", corpo)):
        h = {"Content-Type": "application/json"} | ({} if assinatura is None else {"X-Hub-Signature-256": assinatura})
        assert cliente.post(path, content=corpo.encode(), headers=h).status_code == 401
    assert contar("select count(*) from mensagens where empresa_id = :e", e=conta.empresa_id) == 0


# ---------------------------------------------------------------- planilha "bomba" (R-01, N-17) e modelo (N-31)


def _xlsx(linhas: list[list], mexer=None, parte_extra: tuple[str, bytes] | None = None) -> bytes:
    """Planilha de verdade; `mexer` altera o XML da aba e `parte_extra` acrescenta um arquivo ao pacote."""
    wb = Workbook()
    for linha in linhas:
        wb.active.append(linha)
    saida = io.BytesIO()
    wb.save(saida)
    if mexer is None and parte_extra is None:
        return saida.getvalue()
    final = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(saida.getvalue())) as z, zipfile.ZipFile(final, "w", zipfile.ZIP_DEFLATED) as novo:
        for item in z.infolist():
            dados = z.read(item.filename)
            if mexer is not None and item.filename == "xl/worksheets/sheet1.xml":
                dados = mexer(dados)
            novo.writestr(item.filename, dados)
        if parte_extra is not None:
            novo.writestr(*parte_extra)
    return final.getvalue()


def _erro(conteudo: bytes) -> str:
    with pytest.raises(NegocioException) as e:
        planilha_excel.ler(conteudo)
    return e.value.mensagem


def test_planilha_bomba_e_recusada_cedo():
    base = [["Razão social", "Telefone"], ["Padaria Central", "11999990000"]]
    assert planilha_excel.ler(_xlsx(base)) == base

    # Milhares de linhas VAZIAS (o XML comprime muito): contam no limite de linhas percorridas.
    vazias = b'<row r="3"/>' * 600_000  # ~7 MB de XML em poucos KB compactados
    bomba = _xlsx(base, lambda x: x.replace(b"</sheetData>", vazias + b"</sheetData>"))
    assert len(bomba) < 100_000
    assert "linhas demais" in _erro(bomba)

    # Linha lá no fim da planilha: as vazias do meio também contam.
    longe = _xlsx(base, lambda x: x.replace(b"</sheetData>", b'<row r="900000"><c r="A900000" t="inlineStr"><is><t>x</t></is></c></row></sheetData>'))
    assert "linhas demais" in _erro(longe)

    # Colunas demais.
    larga = _xlsx(base, lambda x: x.replace(b"</sheetData>", b'<row r="3"><c r="XFD3" t="inlineStr"><is><t>x</t></is></c></row></sheetData>'))
    assert "colunas demais" in _erro(larga)

    # Tamanho DESCOMPRIMIDO acima do teto: recusada antes de abrir qualquer parte.
    gorda = _xlsx(base, parte_extra=("xl/media/lixo.bin", b"\0" * (planilha_excel.MAX_DESCOMPRIMIDO + 1)))
    assert len(gorda) < 200_000
    assert "grande demais" in _erro(gorda)

    # O tamanho declarado na aba (1 milhão de linhas x 16 mil colunas) não vale nada.
    mentirosa = _xlsx(base, lambda x: x.replace(b"<sheetData>", b'<dimension ref="A1:XFD1048576"/><sheetData>', 1)
                      if b"<dimension" not in x else x.replace(b'ref="A1:B2"', b'ref="A1:XFD1048576"'))
    assert planilha_excel.ler(mentirosa) == base


def test_importacao_recusa_a_bomba_limita_o_vendedor_e_uma_por_vez(cliente, conta):
    precisa_de(cliente, "/api/importacao/leads", "/api/leads")
    v = conta.novo_usuario("VENDEDOR")
    vazias = b'<row r="3"/>' * 600_000
    bomba = _xlsx([["Razão social"], ["Padaria"]], lambda x: x.replace(b"</sheetData>", vazias + b"</sheetData>"))
    r = importar(v, "/api/importacao/leads", bomba, "leads.xlsx")
    assert r.status_code == 400 and "linhas demais" in r.json()["erro"]
    assert v.get("/api/leads").json()["total"] == 0

    # Vendedor: lotes de até 500 linhas (a gestão segue com 5.000).
    muitas = ("Razão social\n" + "".join(f"Empresa {i}\n" for i in range(rotas_integracao.MAXIMO_DO_VENDEDOR + 1))).encode()
    r = importar(v, "/api/importacao/leads", muitas)
    assert r.status_code == 400 and "Vendedor importa até 500" in r.json()["erro"]
    # CSV com linhas demais para qualquer papel: para de ler cedo.
    demais = ("Razão social\n" + "x\n" * 5002).encode()
    assert "mais de 5000 linhas" in importar(conta, "/api/importacao/leads", demais).json()["erro"]

    # Uma importação por empresa de cada vez.
    rotas_integracao._importando.add(conta.empresa_id)
    try:
        r = importar(conta, "/api/importacao/leads", "Razão social\nPadaria\n".encode())
        assert r.status_code == 429
    finally:
        rotas_integracao._importando.discard(conta.empresa_id)
    assert importar(conta, "/api/importacao/leads", "Razão social\nPadaria\n".encode()).json()["criados"] == 1
    assert rotas_integracao._importando == set()


def test_modelo_em_excel_nao_carrega_formula():
    conteudo = planilha_excel.gerar_modelo("oportunidades", {"etapas": ["=1+1", "Proposta"], "tipos": ["+cmd|' /C calc'!A0"],
                                                               "responsaveis": ["=cmd|x@y.com", "@ana@x.com", "-1@x.com"]})
    listas = load_workbook(io.BytesIO(conteudo))["Listas"]
    celulas = [c for linha in listas.iter_rows() for c in linha if c.value is not None]
    assert "=1+1" in [c.value for c in celulas] and "=cmd|x@y.com" in [c.value for c in celulas]
    assert all(c.data_type == "s" for c in celulas)


# ---------------------------------------------------------------- campo livre "extras" (R-11)


def test_extras_gigante_ou_aninhado_e_recusado(cliente, conta):
    precisa_de(cliente, "/api/leads")
    for extras in ({"k": "x" * 5000}, {"k": {"a": {"b": 1}}}, {"k": [1, 2, 3]}, {str(i): 1 for i in range(150)}, {"k" * 50: 1}):
        r = conta.post("/api/leads", {"razaoSocial": "Com extras", "extras": extras})
        assert r.status_code == 400, list(extras)[:1]
    assert conta.post("/api/leads", {"razaoSocial": "Com extras", "extras": {"999": "valor comum"}}).status_code == 201
