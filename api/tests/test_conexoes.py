"""Conexões com o sistema do cliente: o Vantia entra na API dele e busca leads e oportunidades."""
import json

import httpx
import pytest

from vantia.modulos.conexao import servico


class OutroSistema:
    """Dublê do CRM do cliente: login que devolve token e duas listas."""

    def __init__(self):
        self.chamadas = []
        self.leads = [
            {"id": 501, "empresa": {"nome": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90"},
             "contato": "Joana Lima", "fone": "(11) 99999-0000", "situacao": "Novo"},
            {"id": 502, "empresa": {"nome": "Oficina do Zé"}, "contato": "Zé", "fone": None, "situacao": "Novo"},
            {"id": 503, "empresa": {"nome": None}, "contato": "Sem empresa"},
            "linha estragada",
        ]

    def __call__(self, metodo, url, *, cabecalhos=None, corpo=None):
        self.chamadas.append((metodo, url, dict(cabecalhos or {}), corpo))
        cab = cabecalhos or {}

        def resp(status, dado):
            return httpx.Response(status, json=dado, request=httpx.Request(metodo, url))

        if url.endswith("/api/auth/login"):
            if corpo == {"username": "integra", "password": "segredo-do-cliente"}:
                return resp(200, {"dados": {"token": "tok-123"}})
            return resp(401, {"erro": "senha errada"})
        if url.endswith("/entrar-com-cookie"):
            return httpx.Response(200, json={"ok": True}, headers={"set-cookie": "sessao=abc123; Path=/; HttpOnly"},
                                  request=httpx.Request(metodo, url))
        if "/api/leads" in url:
            if cab.get("Authorization") != "Bearer tok-123" and cab.get("Cookie") != "sessao=abc123":
                return resp(401, {})
            return resp(200, {"content": self.leads, "total": len(self.leads)})
        if "/v2/negocios" in url:
            if cab.get("X-Api-Key") != "chave-fixa":
                return resp(403, {})
            return resp(200, [{"codigo": "N-1", "nome": "Link 500MB - Padaria", "cliente": "Padaria Central LTDA",
                               "fase": "Proposta", "total": 14900.0}])
        return resp(404, {})


@pytest.fixture
def outro(monkeypatch):
    o = OutroSistema()
    monkeypatch.setattr(servico, "_pedir", o)
    return o


def test_conecta_por_login_testa_e_busca_leads_sem_duplicar(cliente, nova_conta, outro):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    gestor = a.novo_usuario("GESTOR")
    assert gestor.get("/api/conexoes").status_code == 403  # só o administrador

    # Validações de cadastro.
    assert a.post("/api/conexoes", {"urlBase": "https://crm.cliente.com.br"}).json() == {"erro": "Dê um nome para a conexão."}
    assert a.post("/api/conexoes", {"nome": "x", "urlBase": "ftp://x"}).status_code == 400
    assert a.post("/api/conexoes", {"nome": "x", "urlBase": "https://crm.cliente.com.br", "autenticacao": "LOGIN",
                                    "loginCaminho": "/api/auth/login"}).json() == {"erro": "Informe os dados de login (usuário e senha)."}

    r = a.post("/api/conexoes", {"nome": "CRM antigo", "urlBase": "https://crm.cliente.com.br/", "autenticacao": "LOGIN",
                                 "loginCaminho": "/api/auth/login", "loginCampo": "dados.token",
                                 "segredo": json.dumps({"username": "integra", "password": "segredo-do-cliente"})})
    assert r.status_code == 201, r.text
    c = r.json()
    assert c["urlBase"] == "https://crm.cliente.com.br" and c["temSegredo"] is True and c["buscas"] == []
    assert "segredo-do-cliente" not in r.text and "segredo-do-cliente" not in a.get("/api/conexoes").text  # nunca volta
    assert b.get("/api/conexoes").json() == []  # a outra empresa não vê
    assert b.post(f"/api/conexoes/{c['id']}/testar").status_code == 404

    # Testar: só o acesso; depois lendo a lista (com e sem dizer onde ela está).
    assert a.post(f"/api/conexoes/{c['id']}/testar").json() == {"ok": True, "mensagem": "Login aceito."}
    t = a.post(f"/api/conexoes/{c['id']}/testar", {"caminho": "/api/leads?size=500"}).json()
    assert t["ok"] is False and '"content"' in t["erro"]  # a dica aponta o campo da lista
    t = a.post(f"/api/conexoes/{c['id']}/testar", {"caminho": "/api/leads?size=500", "listaEm": "content"}).json()
    assert t["ok"] is True and t["total"] == 4 and "empresa.nome" in t["campos"] and "id" in t["campos"]
    assert outro.chamadas[-1][1] == "https://crm.cliente.com.br/api/leads?size=500"

    # Busca: o mapa liga os campos do Vantia aos de lá.
    busca = {"destino": "LEADS", "caminho": "/api/leads?size=500", "listaEm": "content",
             "mapa": {"codigoExterno": "id", "razaoSocial": "empresa.nome", "cnpj": "empresa.cnpj", "contatoNome": "contato",
                      "telefone": "fone", "status": "situacao", "campoQueNaoExiste": "x"}}
    assert a.post(f"/api/conexoes/{c['id']}/buscas", {**busca, "mapa": {"cnpj": "empresa.cnpj"}}).status_code == 400
    r = a.post(f"/api/conexoes/{c['id']}/buscas", busca)
    assert r.status_code == 201, r.text
    bid = r.json()["id"]
    assert "campoQueNaoExiste" not in r.json()["mapa"]
    assert b.post(f"/api/conexoes/buscas/{bid}/rodar").status_code == 404

    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert (j["ok"], j["recebidos"], j["criados"], j["atualizados"], j["erros"]) == (True, 4, 2, 0, 2), j
    assert [e["linha"] for e in j["primeirosErros"]] == [3, 4]
    leads = a.get("/api/leads").json()["itens"]
    assert sorted(x["razaoSocial"] for x in leads) == ["Oficina do Zé", "Padaria Central LTDA"]
    assert b.get("/api/leads").json()["itens"] == []

    # De novo, com um dado alterado lá: atualiza, não duplica.
    outro.leads[0]["contato"] = "Joana L. Souza"
    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert (j["criados"], j["atualizados"], j["erros"]) == (0, 2, 2)
    assert len(a.get("/api/leads").json()["itens"]) == 2
    ultima = a.get("/api/conexoes").json()[0]["buscas"][0]
    assert ultima["ultimoOk"] is True and "2 atualizado(s)" in ultima["ultimoResultado"]

    # Senha trocada no outro sistema: o erro aparece na tela e fica anotado.
    a.put(f"/api/conexoes/{c['id']}", {"nome": "CRM antigo", "urlBase": "https://crm.cliente.com.br", "autenticacao": "LOGIN",
                                       "loginCaminho": "/api/auth/login", "loginCampo": "dados.token",
                                       "segredo": json.dumps({"username": "integra", "password": "errada"})})
    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert j["ok"] is False and "login" in j["erro"].lower()
    assert a.get("/api/conexoes").json()[0]["buscas"][0]["ultimoOk"] is False

    # Sistema que guarda a sessão em cookie (sem token no corpo do login): o cookie vai nas buscas.
    a.put(f"/api/conexoes/{c['id']}", {"nome": "CRM antigo", "urlBase": "https://crm.cliente.com.br", "autenticacao": "LOGIN",
                                       "loginCaminho": "/entrar-com-cookie", "segredo": json.dumps({"usuario": "x", "senha": "y"})})
    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert j["ok"] is True and outro.chamadas[-1][2].get("Cookie") == "sessao=abc123"

    # Excluir a conexão leva as buscas junto.
    assert a.delete(f"/api/conexoes/{c['id']}").status_code == 204
    assert a.get("/api/conexoes").json() == []


def test_conecta_por_chave_busca_oportunidades_e_roda_sozinha(cliente, nova_conta, outro):
    a = nova_conta("Empresa A")
    c = a.post("/api/conexoes", {"nome": "ERP", "urlBase": "https://erp.cliente.com.br", "autenticacao": "CABECALHO",
                                 "cabecalho": "X-Api-Key", "segredo": "chave-fixa"}).json()
    # Editar sem mandar a chave mantém a que está guardada.
    assert a.put(f"/api/conexoes/{c['id']}", {"nome": "ERP novo", "urlBase": "https://erp.cliente.com.br",
                                              "autenticacao": "CABECALHO", "cabecalho": "X-Api-Key"}).json()["nome"] == "ERP novo"
    r = a.post(f"/api/conexoes/{c['id']}/buscas", {"destino": "OPORTUNIDADES", "caminho": "/v2/negocios", "automatica": True,
                                                   "mapa": {"codigoExterno": "codigo", "titulo": "nome", "empresa": "cliente",
                                                            "etapa": "fase", "valor": "total"}})
    assert r.status_code == 201, r.text

    servico.rodar_automaticas()  # o que o trabalhador faz de hora em hora
    ops = a.get("/api/oportunidades").json()
    itens = ops["itens"] if isinstance(ops, dict) else ops
    assert [o["titulo"] for o in itens] == ["Link 500MB - Padaria"]
    b = a.get("/api/conexoes").json()[0]["buscas"][0]
    assert b["ultimoOk"] is True and "1 novo(s)" in b["ultimoResultado"]
    assert outro.chamadas[-1][2].get("X-Api-Key") == "chave-fixa"

    campos = a.get("/api/conexoes/campos").json()
    assert {x["campo"] for x in campos["LEADS"]["campos"]} >= {"codigoExterno", "razaoSocial", "responsavel"}
