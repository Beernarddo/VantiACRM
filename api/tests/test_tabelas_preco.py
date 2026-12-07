"""Tabelas de preço livres: colunas e linhas da empresa, isoladas entre empresas. (Porte do TabelasPrecoTest.)"""


def _tabela(nome, linhas):
    return {"nome": nome, "descricao": "Vigente em dezembro", "linhas": linhas,
            "colunas": [{"nome": "Produto", "tipo": "TEXTO"}, {"nome": "Mensal 12m", "tipo": "MOEDA"},
                        {"nome": "Mensal 24m", "tipo": "MOEDA"}, {"nome": "Desconto", "tipo": "PERCENTUAL"}]}


def test_tabela_livre_com_validacao(nova_conta):
    a = nova_conta()
    v = a.novo_usuario("VENDEDOR")
    linhas = [["Link 500 MB", "1.500,00", "1.350,00", "10%"], ["Link 1 GB", "2500", "2.250,00", ""], ["", "", "", ""]]
    assert v.post("/api/tabelas-preco", _tabela("Links", linhas)).status_code == 403
    r = a.post("/api/tabelas-preco", _tabela("Links", linhas))
    assert r.status_code == 201 and r.json()["podeEditar"] is True and r.json()["atualizadoPor"]["id"] == a.usuario_id
    id_ = r.json()["id"]

    t = v.get(f"/api/tabelas-preco/{id_}").json()
    assert t["colunas"][1] == {"nome": "Mensal 12m", "tipo": "MOEDA"} and len(t["colunas"]) == 4
    assert len(t["linhas"]) == 2  # linha vazia sai
    assert t["linhas"][0][1] == "1.500,00" and t["podeEditar"] is False
    resumo = v.get("/api/tabelas-preco").json()[0]
    assert resumo["linhas"] == 2 and resumo["colunas"] == ["Produto", "Mensal 12m", "Mensal 24m", "Desconto"]
    assert set(resumo) == {"id", "nome", "descricao", "colunas", "linhas", "atualizadoPor", "atualizadoEm"}

    for corpo, msg in [(_tabela("Erro", [["X", "abc", "", ""]]), 'Linha 1, coluna Mensal 12m: "abc" não é um número.'),
                       ({"nome": "Sem colunas", "colunas": [], "linhas": []}, "A tabela precisa de pelo menos uma coluna."),
                       ({"nome": "Repetida", "linhas": [], "colunas": [{"nome": "A", "tipo": "TEXTO"}, {"nome": "a", "tipo": "TEXTO"}]},
                        "Coluna repetida: a"),
                       ({"nome": "", "colunas": [], "linhas": []}, "Dê um nome para a tabela."),
                       ({"nome": "Tipo", "linhas": [], "colunas": [{"nome": "A", "tipo": "COR"}]}, "Dados inválidos."),
                       ({"nome": "Sem tipo", "linhas": [], "colunas": [{"nome": "A"}]}, "Toda coluna precisa de nome e tipo."),
                       ({"nome": "Muitas", "linhas": [], "colunas": [{"nome": f"C{i}", "tipo": "TEXTO"} for i in range(21)]},
                        "No máximo 20 colunas.")]:
        r = a.post("/api/tabelas-preco", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo

    r = a.post(f"/api/tabelas-preco/{id_}/duplicar")
    assert r.status_code == 201
    copia = r.json()["id"]
    assert a.get(f"/api/tabelas-preco/{copia}").json()["nome"] == "Cópia de Links"
    # Célula numérica (sem aspas) vira texto.
    r = a.put(f"/api/tabelas-preco/{copia}", _tabela("Links promo", [["Link 300 MB", "99,90", "", 5]]))
    assert r.status_code == 200 and r.json()["linhas"] == [["Link 300 MB", "99,90", "", "5"]]
    assert [x["nome"] for x in a.get("/api/tabelas-preco").json()] == ["Links", "Links promo"]
    assert v.put(f"/api/tabelas-preco/{copia}", _tabela("X", [])).status_code == 403

    b = nova_conta()
    assert b.get("/api/tabelas-preco").json() == []
    r = b.get(f"/api/tabelas-preco/{id_}")
    assert r.status_code == 404 and r.json() == {"erro": "Tabela de preço não encontrado."}
    assert b.put(f"/api/tabelas-preco/{id_}", _tabela("Hack", [])).status_code == 404
    assert b.delete(f"/api/tabelas-preco/{id_}").status_code == 404
    assert v.delete(f"/api/tabelas-preco/{id_}").status_code == 403
    assert a.delete(f"/api/tabelas-preco/{id_}").status_code == 204
    assert a.get(f"/api/tabelas-preco/{id_}").status_code == 404
