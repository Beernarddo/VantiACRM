"""Campos personalizados nos cadastros de cliente, contato e lead. (Porte de CamposTest, na parte
que toca estes cadastros; a parte de oportunidade fica com o módulo dela.)"""
from apoio_clientes import criado


def _campo(conta, entidade, nome, tipo, opcoes=None, obrigatorio=False) -> int:
    corpo = {"entidade": entidade, "nome": nome, "tipo": tipo, "obrigatorio": obrigatorio}
    if opcoes is not None:
        corpo["opcoes"] = opcoes
    return criado(conta.suporte().post("/api/campos", corpo))


def test_cliente_com_campos_personalizados(conta):
    v = conta.novo_usuario("VENDEDOR")
    velocidade = str(_campo(conta, "CLIENTE", "Velocidade", "LISTA", "100MB\n500MB\n1GB", True))
    linhas = str(_campo(conta, "CLIENTE", "Nº de linhas", "NUMERO"))
    assert len(v.get("/api/campos?entidade=CLIENTE").json()) == 2

    # Obrigatório e opção inválida
    r = v.post("/api/organizacoes", {"nome": "Sem velocidade", "extras": {}})
    assert r.status_code == 400 and r.json() == {"erro": 'Preencha o campo "Velocidade".'}
    assert v.post("/api/organizacoes", {"nome": "X", "extras": {velocidade: "10GB"}}).status_code == 400

    cli = criado(v.post("/api/organizacoes", {"nome": "Hotel Azul", "extras": {velocidade: "500MB", linhas: "1.200"}}))
    extras = v.get(f"/api/organizacoes/{cli}").json()["organizacao"]["extras"]
    assert extras == {velocidade: "500MB", linhas: 1200}

    # Atualização sem "extras" (ex.: importação) mantém os valores.
    v.put(f"/api/organizacoes/{cli}", {"nome": "Hotel Azul LTDA"})
    assert v.get(f"/api/organizacoes/{cli}").json()["organizacao"]["extras"][velocidade] == "500MB"

    # Desativar o campo: some da lista, o valor gravado continua.
    conta.suporte().delete(f"/api/campos/{linhas}")
    assert len(v.get("/api/campos?entidade=CLIENTE").json()) == 1
    assert linhas in v.get(f"/api/organizacoes/{cli}").json()["organizacao"]["extras"]


def test_contato_e_lead_com_campos_personalizados(conta):
    aniversario = str(_campo(conta, "CONTATO", "Aniversário", "DATA"))
    decisor = str(_campo(conta, "LEAD", "Decisor", "SIM_NAO"))
    assert conta.post("/api/contatos", {"nome": "Ana", "extras": {aniversario: "amanhã"}}).status_code == 400
    c = criado(conta.post("/api/contatos", {"nome": "Ana", "extras": {aniversario: "1990-05-20"}}))
    assert conta.get(f"/api/contatos/{c}").json()["contato"]["extras"] == {aniversario: "1990-05-20"}
    lead = conta.post("/api/leads", {"razaoSocial": "Lead", "extras": {decisor: "sim"}}).json()
    assert lead["extras"] == {decisor: True}
    # A nota do lead enxerga o campo personalizado.
    chaves = [c["chave"] for c in conta.get("/api/leads/pontuacao").json()["campos"]]
    assert chaves == ["ORIGEM", "CAMPANHA", "INTERESSE", "CONTATO", "TELEFONE", "EMAIL", "CNPJ", f"c{decisor}"]
    conta.put("/api/leads/pontuacao", [{"campo": f"c{decisor}", "operador": "PREENCHIDO", "pontos": 25}])
    assert conta.get(f"/api/leads/{lead['id']}").json()["pontuacao"] == 25


def test_campos_de_outra_empresa_nao_valem(nova_conta):
    a, b = nova_conta(), nova_conta()
    campo_a = str(_campo(a, "LEAD", "Segredo da A", "TEXTO"))
    lead = criado(b.post("/api/leads", {"razaoSocial": "Lead B", "extras": {campo_a: "valor"}}))
    assert b.get(f"/api/leads/{lead}").json()["extras"] == {}
