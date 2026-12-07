"""Uma empresa nunca vê nem mexe nos clientes, contatos, relacionamentos, leads e regras de outra.
(O "teste igual a este" que IsolamentoEntreEmpresasTest pede a cada módulo, mais
ClientesTest.outraEmpresaNaoMexeNoClienteNemAcha e TabelaCrmTest.outraEmpresaNaoVeNemConverteLead.)"""
from apoio_clientes import criado, rel


def test_outra_empresa_nao_mexe_no_cliente_nem_acha(nova_conta):
    a, b = nova_conta(), nova_conta()
    cli = criado(a.post("/api/organizacoes", {"nome": "Cliente secreto", "telefone": "(11) 5555-6666", "documento": "11222333000144"}))
    assert b.get(f"/api/organizacoes/{cli}").status_code == 404
    assert b.put(f"/api/organizacoes/{cli}", {"nome": "Hack"}).status_code == 404
    assert b.put(f"/api/organizacoes/{cli}/pos-venda", {"farol": "Roxo"}).status_code == 404
    assert b.put(f"/api/organizacoes/{cli}/matriz", {"matrizId": None}).status_code == 404
    assert b.delete(f"/api/organizacoes/{cli}").status_code == 404
    r = b.post(f"/api/organizacoes/{cli}/relacionamentos", rel("Telefone", "x"))
    assert r.status_code == 400 and r.json() == {"erro": "Empresa não encontrada."}
    reg = criado(a.post(f"/api/organizacoes/{cli}/relacionamentos", rel("Telefone", "contato")))
    assert b.delete(f"/api/relacionamentos/{reg}").status_code == 404
    assert b.put(f"/api/relacionamentos/{reg}", rel("Telefone", "hack")).status_code == 404
    assert b.get("/api/crm/busca?q=55556666").json()["clientes"] == []
    assert b.get("/api/organizacoes/resumo").json()["total"] == 0
    assert b.get("/api/organizacoes").json()["total"] == 0
    # O CNPJ é único por empresa, e a matriz não pode ser de outra.
    da_b = criado(b.post("/api/organizacoes", {"nome": "Da B", "documento": "11222333000144"}))
    assert b.put(f"/api/organizacoes/{da_b}/matriz", {"matrizId": cli}).status_code == 404
    assert a.get(f"/api/organizacoes/{cli}").json()["organizacao"]["nome"] == "Cliente secreto"


def test_outra_empresa_nao_ve_contato(nova_conta):
    a, b = nova_conta(), nova_conta()
    cli = criado(a.post("/api/organizacoes", {"nome": "Cliente A"}))
    c = criado(a.post("/api/contatos", {"nome": "Pessoa A", "organizacaoId": cli, "celular": "(11) 91234-5678"}))
    assert b.get(f"/api/contatos/{c}").status_code == 404
    assert b.put(f"/api/contatos/{c}", {"nome": "Hack"}).status_code == 404
    assert b.delete(f"/api/contatos/{c}").status_code == 404
    assert b.get("/api/contatos").json()["total"] == 0
    assert b.get("/api/crm/busca?q=912345678").json()["contatos"] == []
    assert b.post("/api/contatos", {"nome": "X", "organizacaoId": cli}).json() == {"erro": "Empresa não encontrada."}
    cli_b = criado(b.post("/api/organizacoes", {"nome": "Cliente B"}))
    r = b.post(f"/api/organizacoes/{cli_b}/relacionamentos", {**rel("Telefone", "x"), "contatoId": c})
    assert r.status_code == 400 and r.json() == {"erro": "Contato não encontrado."}
    assert a.get(f"/api/contatos/{c}").json()["contato"]["nome"] == "Pessoa A"


def test_outra_empresa_nao_ve_lead_nem_regras(nova_conta):
    a, b = nova_conta(), nova_conta()
    lead = criado(a.post("/api/leads", {"razaoSocial": "Segredo", "codigoExterno": "S-1", "interesse": "Plano",
                                        "telefone": "(11) 4444-3333"}))
    assert b.get(f"/api/leads/{lead}").status_code == 404
    assert b.put(f"/api/leads/{lead}", {"razaoSocial": "Hack"}).status_code == 404
    assert b.post(f"/api/leads/{lead}/converter").status_code == 404
    assert b.delete(f"/api/leads/{lead}").status_code == 404
    assert b.get("/api/leads").json()["total"] == 0
    assert b.get("/api/leads/resumo").json()["total"] == 0
    assert b.get("/api/leads/opcoes").json() == {"interesses": [], "campanhas": []}
    assert b.get("/api/crm/busca?q=44443333").json()["leads"] == []
    assert a.get(f"/api/leads/{lead}").json()["razaoSocial"] == "Segredo"

    # Regras do rodízio e da nota: cada empresa tem as suas, e a fila só aceita gente da própria empresa.
    a.put("/api/distribuicao", [{"usuarios": [a.usuario_id]}])
    a.put("/api/leads/pontuacao", [{"campo": "EMAIL", "operador": "PREENCHIDO", "pontos": 10}])
    assert b.get("/api/distribuicao").json() == [] and b.get("/api/leads/pontuacao").json()["regras"] == []
    r = b.put("/api/distribuicao", [{"usuarios": [a.usuario_id]}])
    assert r.status_code == 400 and r.json() == {"erro": "Usuário da fila não encontrado."}
    regra_a = a.get("/api/distribuicao").json()[0]["id"]
    r = b.put("/api/distribuicao", [{"id": regra_a, "usuarios": [b.usuario_id]}])
    assert r.status_code == 400 and r.json() == {"erro": "Regra não encontrada. Recarregue a tela."}
    assert len(a.get("/api/distribuicao").json()) == 1
