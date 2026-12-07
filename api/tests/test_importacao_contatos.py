"""Pessoas de contato dos clientes vindas de outro sistema: POST /api/integracao/v1/contatos (chave de
API) e o destino CONTATOS do conector. Cria, não duplica (código externo, nome, telefone), atualiza
mantendo o que não veio, aceita número solto por setor, papéis, erro por linha e isolamento."""
import httpx
import pytest

from apoio_integracoes import ComChave, contar, eventos, nova_chave
from vantia.modulos.canal import telefones
from vantia.modulos.conexao import servico as conexoes
from vantia.modulos.contato import servico as contatos
from vantia.nucleo.db import transacao

URL = "/api/integracao/v1/contatos"
PADARIA = {"empresa": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90"}


def _contatos(conta, q: str = "") -> list[dict]:
    r = conta.get("/api/contatos?q=" + q)
    assert r.status_code == 200, r.text
    return r.json()["itens"]


def _contato(conta, id_: int) -> dict:
    r = conta.get(f"/api/contatos/{id_}")
    assert r.status_code == 200, r.text
    return r.json()["contato"]


def _um(api, item: dict) -> dict:
    """Envia uma linha e devolve o item da resposta."""
    r = api.post(URL, [item])
    assert r.status_code == 200, r.text
    return r.json()["itens"][0]


def _total(conta) -> int:
    return contar("select count(*) from contatos where empresa_id = :e", e=conta.empresa_id)


def test_cria_com_tudo_e_erro_so_na_linha(cliente, nova_conta):
    a = nova_conta("Empresa A")
    gestor = a.novo_usuario("GESTOR", "Gestora Paula")
    api = ComChave(cliente, nova_chave(a))
    assert a.post(URL, []).status_code == 401  # login de pessoa não abre a integração

    lote = [
        {"codigoExterno": "P-1", "nome": " Joana Lima ", **PADARIA, "email": "joana@padaria.com.br",
         "telefone": "(11) 3333-0000", "ramal": 21, "celular": "(11) 99999-0000", "cargo": "Gerente",
         "departamento": "Financeiro", "papeis": ["Cobrança", "Autorização"], "observacoes": "Prefere e-mail",
         "responsavel": gestor.email},
        {"nome": "Carlos Souza", "cnpj": "12345678000190", "celular": "11 98888-7777", "papeis": "Legal, instalação"},
        {"empresa": "Padaria Central LTDA", "cargo": "Sem nome nem telefone"},
        {"nome": "Papel Errado", **PADARIA, "papeis": "Dono"},
        {"nome": "E-mail Errado", **PADARIA, "email": "nao-e-email"},
        None,
        {"nome": "Responsável Errado", **PADARIA, "responsavel": "ninguem@lugar.com.br"},
        {"nome": "Telefone Comprido", **PADARIA, "telefone": "1" * 31},
        {"codigoExterno": "P-9", "nome": "Avulso Sem Empresa", "celular": "(21) 97777-6666"},
    ]
    r = api.post(URL, lote)
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["recebidos"], d["criados"], d["atualizados"], d["erros"]) == (9, 3, 0, 6), d
    assert [i["acao"] for i in d["itens"]] == ["CRIADO", "CRIADO", "ERRO", "ERRO", "ERRO", "ERRO", "ERRO", "ERRO", "CRIADO"]
    assert d["itens"][2] == {"linha": 3, "codigoExterno": None, "id": None, "acao": "ERRO",
                             "erro": "Informe o nome ou um telefone do contato."}
    assert d["itens"][3]["erro"] == "Papel desconhecido: Dono (use Legal, Cobrança, Autorização ou Instalação)"
    assert d["itens"][4]["erro"] == "E-mail inválido."
    assert d["itens"][5]["erro"] == "Item vazio."
    assert d["itens"][6]["erro"] == "Responsável não encontrado: ninguem@lugar.com.br"
    assert d["itens"][7]["erro"] == "Telefone muito longo."

    # A empresa foi cadastrada uma vez só (as linhas com erro não deixam resto).
    orgs = a.get("/api/organizacoes?q=Padaria").json()["itens"]
    assert len(orgs) == 1 and _total(a) == 3

    joana = _contato(a, d["itens"][0]["id"])
    assert (joana["nome"], joana["email"], joana["telefone"], joana["ramal"], joana["celular"]) == (
        "Joana Lima", "joana@padaria.com.br", "(11) 3333-0000", "21", "(11) 99999-0000")
    assert (joana["cargo"], joana["departamento"], joana["observacoes"]) == ("Gerente", "Financeiro", "Prefere e-mail")
    assert joana["papeis"] == ["Cobrança", "Autorização"]
    assert joana["organizacao"] == {"id": orgs[0]["id"], "nome": "Padaria Central LTDA"}
    assert joana["responsavel"]["id"] == gestor.id
    carlos = _contato(a, d["itens"][1]["id"])
    assert carlos["papeis"] == ["Legal", "Instalação"] and carlos["organizacao"]["id"] == orgs[0]["id"]
    assert _contato(a, d["itens"][8]["id"])["organizacao"] is None

    # Os números ficam indexados pelo modelo (dígitos de telefone e celular), como os contatos da tela:
    # a busca por número acha, e o WhatsApp também (pelos 8 dígitos finais).
    assert [c["nome"] for c in _contatos(a, "999990000")] == ["Joana Lima"]
    assert [c["nome"] for c in _contatos(a, "98888-7777")] == ["Carlos Souza"]
    assert contar("select busca_telefones from contatos where id = :i", i=joana["id"]) == "11 33330000 11 999990000"
    with transacao(a.empresa_id):
        assert [c.nome for c in contatos.por_final_de_telefone("%" + telefones.final8("5511999990000"))] == ["Joana Lima"]
    assert contar("select codigo_externo from contatos where id = :i", i=joana["id"]) == "P-1"

    criados = eventos(a.empresa_id, "contato.criado")
    assert [e["nome"] for e in criados] == ["Joana Lima", "Carlos Souza", "Avulso Sem Empresa"]
    assert criados[0]["organizacaoId"] == orgs[0]["id"] and criados[0]["celular"] == "(11) 99999-0000"

    # Limites do envio.
    assert api.post(URL, []).json() == {"erro": "Nenhum registro recebido."}
    r = api.post(URL, [{"nome": "x"}] * 501)
    assert r.status_code == 400 and r.json() == {"erro": "Máximo de 500 registros por chamada. Divida em lotes."}


def test_nao_duplica_por_codigo_nome_e_telefone_e_mantem_o_que_nao_veio(cliente, nova_conta):
    a = nova_conta("Empresa A")
    api = ComChave(cliente, nova_chave(a))
    d = api.post(URL, [
        {"codigoExterno": "P-1", "nome": "Joana Lima", **PADARIA, "email": "joana@padaria.com.br",
         "telefone": "(11) 3333-0000", "ramal": "21", "celular": "(11) 99999-0000", "cargo": "Gerente",
         "departamento": "Financeiro", "papeis": "Cobrança"},
        {"nome": "Carlos Souza", **PADARIA, "celular": "11 98888-7777", "papeis": ["Legal"]},
    ]).json()
    joana, carlos = (i["id"] for i in d["itens"])
    assert d["criados"] == 2

    # 1) Pelo código externo: só o cargo veio; o resto fica (inclusive a empresa, que nem foi informada).
    i = _um(api, {"codigoExterno": "P-1", "cargo": "Diretora"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", joana)
    c = _contato(a, joana)
    assert (c["nome"], c["cargo"], c["email"], c["telefone"], c["ramal"], c["celular"], c["departamento"]) == (
        "Joana Lima", "Diretora", "joana@padaria.com.br", "(11) 3333-0000", "21", "(11) 99999-0000", "Financeiro")
    assert c["papeis"] == ["Cobrança"] and c["organizacao"]["nome"] == "Padaria Central LTDA"

    # 2) Pelo nome dentro da mesma organização (sem acento/maiúscula, empresa achada pelo nome).
    i = _um(api, {"nome": "carlos  souza", "empresa": "padaria central ltda", "email": "carlos@padaria.com.br"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", carlos)
    c = _contato(a, carlos)
    assert (c["nome"], c["email"], c["celular"], c["papeis"]) == ("carlos  souza", "carlos@padaria.com.br", "11 98888-7777", ["Legal"])
    # Achado pelo nome, passa a ser reconhecido pelo código: depois pode até mudar de nome.
    i = _um(api, {"codigoExterno": "P-2", "nome": "Carlos Souza", "cnpj": "12345678000190"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", carlos)
    i = _um(api, {"codigoExterno": "P-2", "nome": "Carlos A. Souza"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", carlos) and _contato(a, carlos)["nome"] == "Carlos A. Souza"
    # Mesmo nome em OUTRA organização é outra pessoa.
    i = _um(api, {"nome": "Joana Lima", "empresa": "Oficina do Zé", "celular": "(31) 96666-5555"})
    assert i["acao"] == "CRIADO" and i["id"] != joana

    # 3) Pelo mesmo celular (só dígitos, com ou sem 55) dentro da mesma organização: o nome mudou lá.
    i = _um(api, {"nome": "Joana L. Souza", **PADARIA, "celular": "+55 11 99999-0000"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", joana)
    c = _contato(a, joana)
    assert (c["nome"], c["celular"], c["telefone"], c["cargo"]) == ("Joana L. Souza", "+55 11 99999-0000", "(11) 3333-0000", "Diretora")
    # Celular mandado no campo "telefone" também casa.
    i = _um(api, {"nome": "Carlos Alberto", **PADARIA, "telefone": "(11) 98888-7777"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", carlos)

    # O fixo da empresa é dividido: outra pessoa (outro nome, outro ramal) no mesmo número é contato novo.
    antes = _total(a)
    i = _um(api, {"nome": "Pedro Ramos", **PADARIA, "telefone": "(11) 3333-0000", "ramal": "35"})
    assert i["acao"] == "CRIADO" and _total(a) == antes + 1
    assert _contato(a, joana)["nome"] == "Joana L. Souza"
    # Código diferente = outro registro lá, mesmo com o mesmo nome (dois "Pedro Ramos" no outro sistema).
    i = _um(api, {"codigoExterno": "P-7", "nome": "Pedro Ramos", **PADARIA})
    assert i["acao"] == "ATUALIZADO"  # o primeiro não tinha código: é adotado
    i = _um(api, {"codigoExterno": "P-8", "nome": "Pedro Ramos", **PADARIA})
    assert i["acao"] == "CRIADO"

    assert [e["id"] for e in eventos(a.empresa_id, "contato.atualizado")].count(joana) == 2


def test_contato_so_com_telefone(cliente, nova_conta):
    a = nova_conta("Empresa A")
    api = ComChave(cliente, nova_chave(a))
    d = api.post(URL, [
        {**PADARIA, "telefone": "(11) 3333-1111", "departamento": "Suporte"},
        {**PADARIA, "celular": "(11) 97777-0000"},
        {**PADARIA, "telefone": "(11) 3333-1111", "departamento": "Comercial"},  # o mesmo fixo em outro setor
    ]).json()
    assert [i["acao"] for i in d["itens"]] == ["CRIADO", "CRIADO", "CRIADO"], d
    suporte, solto, comercial = (i["id"] for i in d["itens"])
    assert _contato(a, suporte)["nome"] == "Suporte" and _contato(a, comercial)["nome"] == "Comercial"
    assert _contato(a, solto)["nome"] == "Telefone (11) 97777-0000"
    assert [c["id"] for c in _contatos(a, "977770000")] == [solto]

    # Reenvio: não duplica (casa pelo número) e o setor continua o de cada um.
    d = api.post(URL, [
        {**PADARIA, "telefone": "11 3333 1111", "departamento": "Suporte", "observacoes": "Atende 24h"},
        {**PADARIA, "celular": "11977770000"},
        {**PADARIA, "telefone": "1133331111", "departamento": "comercial"},
    ]).json()
    assert [(i["acao"], i["id"]) for i in d["itens"]] == [("ATUALIZADO", suporte), ("ATUALIZADO", solto), ("ATUALIZADO", comercial)], d
    assert _total(a) == 3 and _contato(a, suporte)["observacoes"] == "Atende 24h"

    # O número solto ganha o nome da pessoa quando ele chega; o telefone continua o mesmo.
    i = _um(api, {"nome": "Marta Reis", **PADARIA, "celular": "(11) 97777-0000", "cargo": "Compradora"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", solto)
    c = _contato(a, solto)
    assert (c["nome"], c["celular"], c["cargo"]) == ("Marta Reis", "(11) 97777-0000", "Compradora")
    # E um número novo sem nome, de quem já tem nome, não apaga o nome.
    i = _um(api, {**PADARIA, "celular": "(11) 97777-0000", "departamento": "Compras"})
    assert (i["acao"], i["id"]) == ("ATUALIZADO", solto)
    assert (_contato(a, solto)["nome"], _contato(a, solto)["departamento"]) == ("Marta Reis", "Compras")
    assert _total(a) == 3


def test_papeis(cliente, nova_conta):
    a = nova_conta("Empresa A")
    api = ComChave(cliente, nova_chave(a))
    base = {"codigoExterno": "P-1", "nome": "Joana Lima", **PADARIA}
    id_ = _um(api, {**base, "papeis": "legal; COBRANCA / Autorização | instalação"})["id"]
    assert _contato(a, id_)["papeis"] == ["Legal", "Cobrança", "Autorização", "Instalação"]
    _um(api, base)  # não veio: mantém
    _um(api, {**base, "papeis": "  "})
    assert _contato(a, id_)["papeis"] == ["Legal", "Cobrança", "Autorização", "Instalação"]
    _um(api, {**base, "papeis": ["Legal"]})  # veio: vale a lista nova
    assert _contato(a, id_)["papeis"] == ["Legal"]
    _um(api, {**base, "papelInstalacao": "sim", "papelLegal": False})  # um campo por papel
    c = _contato(a, id_)
    assert c["papeis"] == ["Instalação"] and (c["papelLegal"], c["papelInstalacao"]) == (False, True)
    _um(api, {**base, "papeis": []})  # lista vazia = nenhum papel
    assert _contato(a, id_)["papeis"] == []
    assert _um(api, {**base, "papelCobranca": "talvez"})["erro"] == 'Valor inválido em "papelCobranca": talvez (use sim ou não)'


def test_isolamento_entre_empresas(cliente, nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    api_a, api_b = ComChave(cliente, nova_chave(a)), ComChave(cliente, nova_chave(b))
    item = {"codigoExterno": "P-1", "nome": "Joana Lima", **PADARIA, "celular": "(11) 99999-0000"}
    da_a = _um(api_a, item)
    assert da_a["acao"] == "CRIADO"
    # O mesmo código, nome, telefone e CNPJ na outra empresa: registro novo, na empresa dela.
    da_b = _um(api_b, {**item, "cargo": "Da empresa B"})
    assert da_b["acao"] == "CRIADO" and da_b["id"] != da_a["id"]
    assert _contato(a, da_a["id"])["cargo"] is None
    assert [c["id"] for c in _contatos(a)] == [da_a["id"]] and [c["id"] for c in _contatos(b)] == [da_b["id"]]
    assert a.get(f"/api/contatos/{da_b['id']}").status_code == 404
    assert len(a.get("/api/organizacoes?q=Padaria").json()["itens"]) == 1
    assert eventos(b.empresa_id, "contato.criado")[0]["id"] == da_b["id"] and len(eventos(a.empresa_id, "contato.criado")) == 1


# ---------------------------------------------------------------- conector


class OutroSistema:
    """Dublê do CRM do cliente: a lista de pessoas de contato e a de contratos."""

    def __init__(self):
        self.pessoas = [
            {"id": 9001, "nome": "Joana Lima", "cliente": {"razao": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90"},
             "fone": "(11) 3333-0000", "celular": "(11) 99999-0000", "setor": "Financeiro", "tipos": ["Cobrança", "Legal"],
             "tecnico": False},
            {"id": 9002, "nome": None, "cliente": {"razao": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90"},
             "fone": "(11) 3333-1111", "setor": "Suporte", "tipos": [], "tecnico": True},
            {"id": 9003, "nome": None, "cliente": {"razao": "Padaria Central LTDA"}},
            "linha estragada",
        ]

    def __call__(self, metodo, url, *, cabecalhos=None, corpo=None):
        def resp(status, dado):
            return httpx.Response(status, json=dado, request=httpx.Request(metodo, url))

        if (cabecalhos or {}).get("X-Api-Key") != "chave-fixa":
            return resp(403, {})
        if "/api/pessoas" in url:
            return resp(200, {"content": self.pessoas})
        if "/api/contratos" in url:
            return resp(200, [{"id": "C-1", "cliente": "Padaria Central LTDA", "produto": "Link 500MB", "mensal": 1200.5,
                               "renova": True, "situacao": "Ativo"}])
        return resp(404, {})


@pytest.fixture
def outro(monkeypatch):
    o = OutroSistema()
    monkeypatch.setattr(conexoes, "_pedir", o)
    return o


def test_conector_busca_contatos_e_contratos(cliente, nova_conta, outro):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    campos = a.get("/api/conexoes/campos").json()
    assert {"LEADS", "OPORTUNIDADES", "CONTATOS", "CONTRATOS"} <= set(campos)
    assert {x["campo"] for x in campos["CONTATOS"]["campos"]} >= {
        "codigoExterno", "nome", "empresa", "cnpj", "email", "telefone", "celular", "ramal", "cargo", "departamento",
        "papeis", "observacoes", "responsavel"}
    assert {x["campo"] for x in campos["CONTRATOS"]["campos"]} >= {"codigoExterno", "empresa", "produto", "valorMensal", "prazoMeses"}

    c = a.post("/api/conexoes", {"nome": "CRM antigo", "urlBase": "https://crm.cliente.com.br", "autenticacao": "CABECALHO",
                                 "cabecalho": "X-Api-Key", "segredo": "chave-fixa"}).json()
    busca = {"destino": "CONTATOS", "caminho": "/api/pessoas?size=1000", "listaEm": "content",
             "mapa": {"codigoExterno": "id", "nome": "nome", "empresa": "cliente.razao", "cnpj": "cliente.cnpj", "telefone": "fone",
                      "celular": "celular", "departamento": "setor", "papeis": "tipos", "papelInstalacao": "tecnico",
                      "campoQueNaoExiste": "x"}}
    r = a.post(f"/api/conexoes/{c['id']}/buscas", {**busca, "mapa": {"empresa": "cliente.razao"}})
    assert r.status_code == 400 and "nome, o telefone ou o celular" in r.json()["erro"]
    r = a.post(f"/api/conexoes/{c['id']}/buscas", busca)
    assert r.status_code == 201, r.text
    bid = r.json()["id"]
    assert r.json()["destino"] == "CONTATOS" and "campoQueNaoExiste" not in r.json()["mapa"]

    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert (j["ok"], j["recebidos"], j["criados"], j["atualizados"], j["erros"]) == (True, 4, 2, 0, 2), j
    assert [e["linha"] for e in j["primeirosErros"]] == [3, 4]
    assert j["primeirosErros"][0]["erro"] == "Informe o nome ou um telefone do contato."
    itens = {x["nome"]: x for x in _contatos(a)}
    assert sorted(itens) == ["Joana Lima", "Suporte"]
    joana = itens["Joana Lima"]
    assert (joana["telefone"], joana["celular"], joana["departamento"]) == ("(11) 3333-0000", "(11) 99999-0000", "Financeiro")
    assert joana["papeis"] == ["Legal", "Cobrança"] and joana["organizacao"]["nome"] == "Padaria Central LTDA"
    assert itens["Suporte"]["papeis"] == ["Instalação"]  # lista vazia + o campo avulso "tecnico": true
    assert _contatos(b) == []

    # De novo, com um dado alterado lá: atualiza, não duplica.
    outro.pessoas[0]["setor"] = "Diretoria"
    j = a.post(f"/api/conexoes/buscas/{bid}/rodar").json()
    assert (j["criados"], j["atualizados"], j["erros"]) == (0, 2, 2), j
    assert len(_contatos(a)) == 2 and _contato(a, joana["id"])["departamento"] == "Diretoria"

    # Contratos pelo mesmo conector (o recebimento é o do módulo de contratos).
    r = a.post(f"/api/conexoes/{c['id']}/buscas", {"destino": "CONTRATOS", "caminho": "/api/contratos",
                                                   "mapa": {"codigoExterno": "id", "empresa": "cliente", "produto": "produto",
                                                            "valorMensal": "mensal", "renovacaoAutomatica": "renova",
                                                            "status": "situacao"}})
    assert r.status_code == 201, r.text
    j = a.post(f"/api/conexoes/buscas/{r.json()['id']}/rodar").json()
    assert (j["ok"], j["criados"], j["erros"]) == (True, 1, 0), j
    org = a.get("/api/organizacoes?q=Padaria").json()["itens"][0]
    contrato = a.get(f"/api/organizacoes/{org['id']}/contratos").json()["itens"][0]
    assert (contrato["produto"], contrato["valorMensal"], contrato["renovacaoAutomatica"], contrato["status"]) == (
        "Link 500MB", 1200.5, True, "ATIVO")
    j = a.post(f"/api/conexoes/buscas/{r.json()['id']}/rodar").json()
    assert (j["criados"], j["atualizados"]) == (0, 1), j
