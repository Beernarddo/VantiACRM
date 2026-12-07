"""Tabela padrão do CRM, na parte dos leads (mesmas colunas que o Nexo puxa), rodízio, nota e times.
(Porte de TabelaCrmTest, da parte de leads de TimesTest e de rodizioDeLeads/pontuacaoDeLeads.)"""
from apoio_clientes import criado, eventos, precisa_rota


def _lead(razao, codigo=None, cnpj=None, interesse=None, **mais) -> dict:
    return {"razaoSocial": razao, "codigoExterno": codigo, "cnpj": cnpj, "interesse": interesse,
            "contatoNome": f"Fulano de {razao}", "telefone": "11 99999-0000", "campanha": "Black Friday",
            "origem": "Site", **mais}


def test_lead_vira_oportunidade_com_empresa_e_contato(conta):
    precisa_rota(conta, "/api/oportunidades")
    org_existente = criado(conta.post("/api/organizacoes", {"nome": "Mercado Bom Preço", "documento": "11.222.333/0001-44"}))
    lead = criado(conta.post("/api/leads", _lead("Mercado Bom Preço LTDA", "EXT-1", "11222333000144", "Link dedicado")))

    assert conta.post(f"/api/leads/{lead}/converter", {"valor": -1}).json() == {"erro": "Valor inválido."}
    r = conta.post(f"/api/leads/{lead}/converter", {"valor": 2400, "mensalidade": 200, "tipo": "Nova venda"})
    assert r.status_code == 200, r.text
    op = r.json()
    assert op["produto"] == "Link dedicado" and op["titulo"] == "Link dedicado - Mercado Bom Preço LTDA"
    assert op["organizacao"]["id"] == org_existente  # achou a empresa pelo CNPJ
    assert op["contato"]["nome"] == "Fulano de Mercado Bom Preço LTDA"
    assert op["mensalidade"] == 200 and op["leadId"] == lead and op["origem"] == "Site" and op["tipo"] == "Nova venda"

    l = conta.get(f"/api/leads/{lead}").json()
    assert l["status"] == "CONVERTIDO" and l["oportunidadeId"] == op["id"] and l["organizacao"]["id"] == org_existente
    r = conta.post(f"/api/leads/{lead}/converter")
    assert r.status_code == 409 and r.json() == {"erro": "Este lead já virou oportunidade."}
    assert conta.delete(f"/api/leads/{lead}").status_code == 409
    # Lead convertido não volta de status pela edição.
    assert conta.put(f"/api/leads/{lead}", _lead("Mercado Bom Preço LTDA", "EXT-1", status="NOVO")).json()["status"] == "CONVERTIDO"

    ev = eventos(conta, "lead.")
    assert [e[0] for e in ev] == ["lead.criado", "lead.convertido", "lead.atualizado"]
    assert ev[1][1]["oportunidadeId"] == op["id"] and ev[1][1]["organizacaoId"] == org_existente
    assert ev[1][2] == conta.usuario_id
    assert [e[0] for e in eventos(conta, "contato.")] == ["contato.criado"]

    # Excluir a oportunidade solta o lead (volta a qualificado) em vez de quebrar.
    assert conta.delete(f"/api/oportunidades/{op['id']}").status_code == 204
    assert conta.get(f"/api/leads/{lead}").json()["status"] == "QUALIFICADO"


def test_lead_sem_empresa_cadastrada_cria_a_empresa(conta):
    precisa_rota(conta, "/api/oportunidades")
    lead = criado(conta.post("/api/leads", {"razaoSocial": "Padaria Nova", "cnpj": "99.888.777/0001-66"}))
    op = conta.post(f"/api/leads/{lead}/converter").json()
    assert op["titulo"] == "Padaria Nova" and op["cnpj"] == "99888777000166" and op["contato"] is None
    assert conta.get("/api/organizacoes?q=padaria").json()["total"] == 1
    assert [e[0] for e in eventos(conta, "organizacao.")] == ["organizacao.criada"]


def test_codigo_externo_eh_unico_por_empresa(nova_conta):
    a, b = nova_conta(), nova_conta()
    primeiro = criado(a.post("/api/leads", _lead("X", "CRM-7")))
    r = a.post("/api/leads", _lead("Y", "CRM-7"))
    assert r.status_code == 409 and r.json() == {"erro": 'Já existe um lead com o código "CRM-7".'}
    assert b.post("/api/leads", _lead("Z", "CRM-7")).status_code == 201  # outra empresa pode usar o mesmo código
    assert a.put(f"/api/leads/{primeiro}", _lead("X2", "CRM-7")).status_code == 200
    outro = criado(a.post("/api/leads", _lead("W", "CRM-8")))
    assert a.put(f"/api/leads/{outro}", _lead("W", "CRM-7")).status_code == 409


def test_cadastro_do_lead(conta):
    for corpo, msg in [({}, "Informe a razão social."), ({"razaoSocial": "X", "origem": "o" * 61}, "Origem muito longa."),
                       ({"razaoSocial": "X", "email": "a b"}, "E-mail inválido."),
                       ({"razaoSocial": "X", "status": "QUENTE"}, "Dados inválidos.")]:
        r = conta.post("/api/leads", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    l = conta.post("/api/leads", _lead(" Alfa ", " A1 ", "12.345.678/0001-00", "Fibra", status="CONVERTIDO")).json()
    assert l["razaoSocial"] == "Alfa" and l["codigoExterno"] == "A1" and l["cnpj"] == "12345678000100"
    assert l["status"] == "NOVO"  # CONVERTIDO só pela conversão
    assert l["responsavel"]["id"] == conta.usuario_id and l["organizacao"] is None and l["oportunidadeId"] is None
    assert l["pontuacao"] is None and l["extras"] == {}
    assert set(l) == {"id", "codigoExterno", "razaoSocial", "cnpj", "contatoNome", "telefone", "email", "interesse", "status",
                      "campanha", "origem", "observacoes", "responsavel", "organizacao", "oportunidadeId", "criadoEm",
                      "atualizadoEm", "extras", "pontuacao"}
    assert conta.put(f"/api/leads/{l['id']}", {"razaoSocial": "Alfa", "status": "EM_CONTATO"}).json()["status"] == "EM_CONTATO"
    assert conta.delete(f"/api/leads/{l['id']}").status_code == 204
    assert conta.get(f"/api/leads/{l['id']}").json() == {"erro": "Lead não encontrado."}
    ev = eventos(conta, "lead.")
    assert [e[0] for e in ev] == ["lead.criado", "lead.atualizado", "lead.excluido"]
    assert ev[0][1]["razaoSocial"] == "Alfa" and ev[0][2] == conta.usuario_id
    aud = conta.suporte().get("/api/auditoria?acao=EXCLUSAO").json()["itens"]
    assert aud[0]["detalhe"] == f"Lead #{l['id']} Alfa"


def test_vendedor_so_ve_os_proprios_leads(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    lead_v2 = criado(conta.post("/api/leads", _lead("Do V2", responsavelId=v2.id)))
    # Vendedor é sempre o dono do que cria, mesmo pedindo outro responsável.
    do_v1 = v1.post("/api/leads", _lead("Do V1", responsavelId=v2.id)).json()
    assert do_v1["responsavel"]["id"] == v1.id

    assert v1.get("/api/leads").json()["total"] == 1
    assert v1.get(f"/api/leads?responsavelId={v2.id}").json()["total"] == 1  # filtro fora do escopo é ignorado
    assert v1.get(f"/api/leads/{lead_v2}").status_code == 404
    assert v1.put(f"/api/leads/{lead_v2}", _lead("Hack")).status_code == 404
    assert v1.post(f"/api/leads/{lead_v2}/converter").status_code == 404
    assert v1.delete(f"/api/leads/{lead_v2}").status_code == 404
    assert v1.get("/api/leads/resumo").json()["total"] == 1
    assert conta.get("/api/leads").json()["total"] == 2
    assert conta.get(f"/api/leads?responsavelId={v2.id}").json()["itens"][0]["razaoSocial"] == "Do V2"
    # O vendedor não passa o próprio lead adiante; a gestão passa.
    assert v1.put(f"/api/leads/{do_v1['id']}", _lead("Do V1", responsavelId=v2.id)).json()["responsavel"]["id"] == v1.id
    assert conta.put(f"/api/leads/{do_v1['id']}", _lead("Do V1", responsavelId=v2.id)).json()["responsavel"]["id"] == v2.id
    assert v1.get("/api/leads").json()["total"] == 0


def test_gestor_ve_so_os_leads_do_proprio_time(conta):
    gestor = conta.novo_usuario("GESTOR")
    v2, fora = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    lead_fora = criado(fora.post("/api/leads", {"razaoSocial": "Lead de fora"}))
    v2.post("/api/leads", {"razaoSocial": "Lead do V2"})
    assert gestor.get("/api/leads").json()["total"] == 2  # sem time definido: vê tudo
    conta.put(f"/api/usuarios/{v2.id}", {"gestorId": gestor.id})
    assert [l["razaoSocial"] for l in gestor.get("/api/leads").json()["itens"]] == ["Lead do V2"]
    assert gestor.get(f"/api/leads/{lead_fora}").status_code == 404
    r = gestor.post("/api/leads", {"razaoSocial": "X", "responsavelId": fora.id})
    assert r.status_code == 400 and r.json() == {"erro": "Escolha alguém da sua equipe como responsável."}
    assert gestor.put("/api/distribuicao", [{"usuarios": [fora.id]}]).json() == {"erro": "Use só pessoas da sua equipe."}
    assert conta.get("/api/leads").json()["total"] == 2
    conta.put(f"/api/usuarios/{v2.id}", {"gestorId": 0})
    assert gestor.get("/api/leads").json()["total"] == 2


def test_filtros_e_resumo_da_tabela(conta):
    conta.post("/api/leads", _lead("Alfa", "A1", "12345678000100", "Fibra", status="QUALIFICADO"))
    conta.post("/api/leads", _lead("Beta", "B1", None, "Telefonia"))
    conta.post("/api/leads", _lead("Gama", "G1", None, "Fibra", status="DESCARTADO", campanha="Natal"))

    assert conta.get("/api/leads?interesse=fibra").json()["total"] == 2
    assert conta.get("/api/leads?campanha=natal").json()["total"] == 1
    assert conta.get("/api/leads?status=QUALIFICADO").json()["total"] == 1
    assert conta.get("/api/leads?status=todos").json()["total"] == 3
    assert conta.get("/api/leads?q=12.345.678").json()["total"] == 1  # busca CNPJ com pontuação
    assert conta.get("/api/leads?q=b1").json()["total"] == 1  # busca pelo código externo
    assert conta.get("/api/leads?q=99999-0000").json()["total"] == 3
    assert conta.get("/api/leads?ate=2020-01-01").json()["total"] == 0
    assert conta.get("/api/leads?de=2020-01-01&ate=2999-01-01").json()["total"] == 3
    assert conta.get("/api/leads?de=amanha").json() == {"erro": "Dados inválidos."}
    assert [l["razaoSocial"] for l in conta.get("/api/leads").json()["itens"]] == ["Gama", "Beta", "Alfa"]
    r = conta.get("/api/leads/resumo").json()
    assert r == {"total": 3, "novos": 1, "emContato": 0, "qualificados": 1, "convertidos": 0, "descartados": 1, "conversao": 0,
                 "semResponsavel": 0}
    assert conta.get("/api/leads/resumo?interesse=Telefonia").json()["conversao"] is None
    assert conta.get("/api/leads/opcoes").json() == {"interesses": ["Fibra", "Telefonia"], "campanhas": ["Black Friday", "Natal"]}
    r = conta.get("/api/leads?status=INVENTADO")
    assert r.status_code == 400 and r.json() == {"erro": "Status de lead inválido."}


def test_rodizio_de_leads(conta):
    v1, v2, v3 = (conta.novo_usuario("VENDEDOR") for _ in range(3))
    assert v1.put("/api/distribuicao", []).status_code == 403
    r = conta.put("/api/distribuicao", [{"usuarios": []}])
    assert r.status_code == 400 and r.json() == {"erro": "Toda regra precisa de pelo menos uma pessoa na fila."}
    assert conta.put("/api/distribuicao", [{"campo": "ORIGEM", "usuarios": [v1.id]}]).status_code == 400
    assert conta.put("/api/distribuicao", [{"campo": "CIDADE", "valor": "x", "usuarios": [v1.id]}]).json() == {"erro": "Dados inválidos."}
    regras = conta.put("/api/distribuicao", [{"campo": "ORIGEM", "valor": "Site", "usuarios": [v3.id]},
                                             {"usuarios": [v1.id, v2.id, v1.id]}])
    assert regras.status_code == 200
    regras = regras.json()
    assert regras[0] == {"id": regras[0]["id"], "campo": "ORIGEM", "valor": "Site", "usuarios": [v3.id],
                         "ultimoUsuarioId": None, "ativo": True}
    assert regras[1]["campo"] is None and regras[1]["usuarios"] == [v1.id, v2.id]
    assert v1.get("/api/distribuicao").json() == regras

    donos = [conta.post("/api/leads", {"razaoSocial": f"Lead {i}"}).json()["responsavel"]["id"] for i in range(4)]
    assert donos == [v1.id, v2.id, v1.id, v2.id]
    assert conta.post("/api/leads", {"razaoSocial": "Do site", "origem": "Site institucional"}).json()["responsavel"]["id"] == v3.id
    # Escolha explícita e lead do vendedor não entram no rodízio.
    assert conta.post("/api/leads", {"razaoSocial": "Escolhido", "responsavelId": v3.id}).json()["responsavel"]["id"] == v3.id
    assert v3.post("/api/leads", {"razaoSocial": "Meu"}).json()["responsavel"]["id"] == v3.id
    assert conta.post("/api/leads", {"razaoSocial": "Próximo"}).json()["responsavel"]["id"] == v1.id
    # Quem foi desativado é pulado; regra desligada não vale; regra fora da lista é apagada.
    conta.put(f"/api/usuarios/{v2.id}", {"ativo": False})
    assert conta.post("/api/leads", {"razaoSocial": "Pula o V2"}).json()["responsavel"]["id"] == v1.id
    r = conta.put("/api/distribuicao", [{"id": regras[1]["id"], "usuarios": [v1.id, v2.id]}])
    assert r.status_code == 400 and r.json()["erro"].endswith("está desativado.")
    depois = conta.put("/api/distribuicao", [{"id": regras[1]["id"], "usuarios": [v1.id], "ativo": False}]).json()
    assert len(depois) == 1 and depois[0]["ativo"] is False and depois[0]["ultimoUsuarioId"] == v1.id
    assert conta.post("/api/leads", {"razaoSocial": "Sem rodízio"}).json()["responsavel"]["id"] == conta.usuario_id


def test_pontuacao_de_leads(conta):
    v = conta.novo_usuario("VENDEDOR")
    assert v.post("/api/leads", {"razaoSocial": "Sem regra"}).json()["pontuacao"] is None
    assert v.put("/api/leads/pontuacao", []).status_code == 403
    r = conta.put("/api/leads/pontuacao", [{"campo": "ORIGEM", "operador": "IGUAL", "pontos": 10}])
    assert r.status_code == 400 and r.json() == {"erro": "Informe o valor da condição."}
    for regra, msg in [({"campo": "CIDADE", "operador": "IGUAL", "valor": "x", "pontos": 1}, "Escolha o campo de cada regra."),
                       ({"campo": "ORIGEM", "valor": "x", "pontos": 1}, "Escolha a condição de cada regra."),
                       ({"campo": "ORIGEM", "operador": "MAIOR", "valor": "x", "pontos": 1}, "Dados inválidos."),
                       ({"campo": "ORIGEM", "operador": "IGUAL", "valor": "x", "pontos": 0}, "Pontos de -100 a 100 (diferente de zero).")]:
        assert conta.put("/api/leads/pontuacao", [regra]).json() == {"erro": msg}
    salvas = conta.put("/api/leads/pontuacao", [
        {"campo": "ORIGEM", "operador": "CONTEM", "valor": "indica", "pontos": 50},
        {"campo": "EMAIL", "operador": "PREENCHIDO", "valor": "ignorado", "pontos": 20},
        {"campo": "INTERESSE", "operador": "CONTEM", "valor": "estudante", "pontos": -40}]).json()
    assert [(s["campo"], s["operador"], s["valor"], s["pontos"]) for s in salvas] == [
        ("ORIGEM", "CONTEM", "indica", 50), ("EMAIL", "PREENCHIDO", None, 20), ("INTERESSE", "CONTEM", "estudante", -40)]
    assert len(v.get("/api/leads/pontuacao").json()["regras"]) == 3
    v.post("/api/leads", {"razaoSocial": "Frio", "interesse": "Plano estudante"})
    v.post("/api/leads", {"razaoSocial": "Quente", "origem": "Indicação", "email": "x@quente.com"})
    v.post("/api/leads", {"razaoSocial": "Morno", "email": "y@morno.com"})
    pagina = v.get("/api/leads?ordem=nota").json()
    itens = pagina["itens"]
    assert (itens[0]["razaoSocial"], itens[0]["pontuacao"]) == ("Quente", 70)
    assert itens[1]["razaoSocial"] == "Morno" and pagina["total"] == 4 and pagina["totalPaginas"] == 1
    # Nota mínima é 0.
    assert next(i for i in itens if i["razaoSocial"] == "Frio")["pontuacao"] == 0
    assert v.get("/api/leads?ordem=nota&pagina=1").json()["itens"] == []
