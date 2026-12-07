"""Portfólio (produtos) e itens da proposta, com o recálculo dos valores da oportunidade. (Porte do PropostaTest.)"""
from apoio_vendas import nova_op, organizacao


def test_itens_da_proposta_recalculam_a_oportunidade(nova_conta):
    a = nova_conta("A")
    v = a.novo_usuario("VENDEDOR")
    assert v.post("/api/produtos", {"nome": "X"}).status_code == 403  # vendedor não cadastra produto
    r = a.post("/api/produtos", {"nome": " Link 500MB ", "precoMensal": 1000, "precoInstalacao": 500})
    assert r.status_code == 201
    assert r.json() == {"id": r.json()["id"], "codigo": None, "nome": "Link 500MB", "descricao": None, "precoMensal": 1000,
                        "precoInstalacao": 500, "unidade": None, "ativo": True}
    link = r.json()["id"]
    fone = a.post("/api/produtos", {"nome": "Telefone IP", "precoMensal": 50}).json()["id"]
    assert len(v.get("/api/produtos").json()) == 2
    for corpo, msg in [({"nome": ""}, "Informe o nome do produto."), ({"nome": "x", "precoMensal": -1}, "Preço inválido."),
                       ({"nome": "x", "unidade": "u" * 21}, "Unidade muito longa.")]:
        assert a.post("/api/produtos", corpo).json() == {"erro": msg}
    # Inativo sai da lista (e volta com ?inativos=true).
    assert a.put(f"/api/produtos/{fone}", {"nome": "Telefone IP", "ativo": False}).json()["ativo"] is False
    assert [p["id"] for p in v.get("/api/produtos").json()] == [link]
    assert [p["id"] for p in v.get("/api/produtos?inativos=true").json()] == [link, fone]
    assert v.put(f"/api/produtos/{link}", {"nome": "Y"}).status_code == 403

    cli = organizacao(a, "Hotel Azul", documento="11222333000144", endereco="Rua A, 10", cidade="Santos", uf="SP")
    op = nova_op(v, "Proposta hotel", organizacaoId=cli)
    assert v.get(f"/api/oportunidades/{op}/itens").json() == {"prazoMeses": 12, "itens": [], "mensalidade": 0, "instalacao": 0,
                                                             "valorTotal": 0}

    itens = v.put(f"/api/oportunidades/{op}/itens", {"prazoMeses": 24, "itens": [
        {"produtoId": link, "quantidade": 2},  # preço do catálogo: 2 x 1000/mês, 2 x 500 instalação
        {"descricao": "Ramais extras", "quantidade": 10, "precoMensal": 20, "descontoPct": 50}]})  # 10 x 20 com 50% = 100/mês
    assert itens.status_code == 200
    j = itens.json()
    assert (j["mensalidade"], j["instalacao"], j["valorTotal"], j["prazoMeses"]) == (2100, 1000, 51400, 24)  # 2100 x 24 + 1000
    assert j["itens"][0]["descricao"] == "Link 500MB" and j["itens"][0]["produtoId"] == link and j["itens"][0]["totalMensal"] == 2000
    assert j["itens"][1]["produtoId"] is None and j["itens"][1]["totalMensal"] == 100 and j["itens"][1]["id"]
    assert v.get(f"/api/oportunidades/{op}/itens").json()["valorTotal"] == 51400

    d = v.get(f"/api/oportunidades/{op}").json()
    o = d["oportunidade"]
    assert o["valor"] == 51400 and o["mensalidade"] == 2100 and o["instalacao"] == 1000 and o["produto"] == "Link 500MB"
    assert d["historico"][0]["texto"] == "Atualizou a proposta: 2 item(ns), R$\u00a02.100,00/mês por 24 meses, total R$\u00a051.400,00."

    p = v.get(f"/api/oportunidades/{op}/proposta").json()
    assert p["numero"] == op and p["titulo"] == "Proposta hotel" and len(p["itens"]["itens"]) == 2
    assert p["cliente"] == {"nome": "Hotel Azul", "documento": "11222333000144", "endereco": "Rua A, 10, Santos - SP",
                            "telefone": None, "email": None}
    assert p["fornecedor"] == {"nome": "A", "documento": None, "endereco": None, "telefone": None, "email": None}
    assert p["vendedorEmail"] == v.email and p["contato"] is None
    assert p["observacao"] == "Proposta válida por 15 dias. Valores em reais."

    # Regras: desconto acima de 100, item sem nada, produto de outra empresa, oportunidade fechada.
    url = f"/api/oportunidades/{op}/itens"
    for corpo, msg in [({"itens": [{"descricao": "x", "quantidade": 1, "descontoPct": 150}]}, "Desconto de 0 a 100%."),
                       ({"itens": [{"descricao": "x"}]}, "Informe a quantidade."),
                       ({"itens": [{"descricao": "x", "quantidade": 0}]}, "Quantidade inválida."),
                       ({"itens": [{"quantidade": 1}]}, "Todo item precisa de produto ou descrição."),
                       ({"prazoMeses": 121, "itens": []}, "Prazo de 1 a 120 meses."),
                       ({"itens": [{"descricao": "x", "quantidade": 1}] * 51}, "No máximo 50 itens.")]:
        r = v.put(url, corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    b = nova_conta("B")
    produto_b = b.post("/api/produtos", {"nome": "Da B", "precoMensal": 1}).json()["id"]
    r = v.put(url, {"itens": [{"produtoId": produto_b, "quantidade": 1}]})
    assert r.status_code == 400 and r.json() == {"erro": "Produto não encontrado."}
    # O erro desfez tudo: os itens continuam lá.
    assert len(v.get(url).json()["itens"]) == 2
    assert b.get(f"/api/oportunidades/{op}/proposta").status_code == 404
    assert b.put(f"/api/produtos/{link}", {"nome": "Hack"}).status_code == 404
    v.post(f"/api/oportunidades/{op}/ganhar")
    r = v.put(url, {"itens": []})
    assert r.status_code == 409 and r.json() == {"erro": "Oportunidade fechada: reabra para mudar a proposta."}
    # Excluir a oportunidade leva os itens junto.
    assert a.delete(f"/api/oportunidades/{op}").status_code == 204


def test_venda_avulsa_o_desconto_incide_no_valor_unico(cliente, nova_conta):
    """Produto cobrado uma vez só (sem mensalidade): o preço fica no valor único e aceita desconto.
    Em item recorrente, o desconto continua só na mensalidade (a instalação entra cheia)."""
    a = nova_conta("Loja A")
    camiseta = a.post("/api/produtos", {"nome": "Camiseta", "precoInstalacao": 100}).json()
    assert camiseta["precoMensal"] is None and camiseta["precoInstalacao"] == 100
    op = nova_op(a, "Pedido de camisetas")
    j = a.put(f"/api/oportunidades/{op}/itens", {"itens": [
        {"produtoId": camiseta["id"], "quantidade": 10, "descontoPct": 10},  # 10 x 100 com 10% = 900, uma vez
        {"descricao": "Plano", "quantidade": 1, "precoMensal": 50, "precoInstalacao": 200, "descontoPct": 10}]}).json()  # 45/mês + 200
    assert (j["itens"][0]["totalMensal"], j["itens"][0]["totalInstalacao"]) == (0, 900)
    assert (j["itens"][1]["totalMensal"], j["itens"][1]["totalInstalacao"]) == (45, 200)
    assert (j["mensalidade"], j["instalacao"], j["valorTotal"]) == (45, 1100, 45 * 12 + 1100)
