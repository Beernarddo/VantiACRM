"""Lead sem responsável: a fila que só a gestão vê e distribui (atribuição em massa ou rodízio),
a importação com "sem responsavel", a conversão de um lead da fila e o isolamento entre empresas."""
from apoio_clientes import criado, eventos, precisa_rota
from apoio_integracoes import ComChave, importar, nova_chave, precisa_de


def _na_fila(quem, razao: str, **mais) -> int:
    """Cria um lead sem responsável (a gestão manda `responsavelId: null` de propósito)."""
    r = quem.post("/api/leads", {"razaoSocial": razao, "responsavelId": None, **mais})
    assert r.status_code == 201, r.text
    assert r.json()["responsavel"] is None
    return r.json()["id"]


def _razoes(r) -> list[str]:
    assert r.status_code == 200, r.text
    return sorted(l["razaoSocial"] for l in r.json()["itens"])


def test_fila_so_a_gestao_ve(conta):
    gestor, v1, v2 = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    fila = _na_fila(conta, "Na fila")
    criado(v1.post("/api/leads", {"razaoSocial": "Do V1"}))
    criado(v2.post("/api/leads", {"razaoSocial": "Do V2"}))

    # Administrador e gestor (sem time) veem a fila junto com o resto.
    assert _razoes(conta.get("/api/leads")) == ["Do V1", "Do V2", "Na fila"]
    assert _razoes(gestor.get("/api/leads")) == ["Do V1", "Do V2", "Na fila"]
    assert conta.get(f"/api/leads/{fila}").json()["responsavel"] is None
    assert gestor.get(f"/api/leads/{fila}").status_code == 200

    # Vendedor não vê a fila: nem na lista, nem pelo filtro, nem abrindo, editando, convertendo ou excluindo.
    assert _razoes(v1.get("/api/leads")) == ["Do V1"]
    assert v1.get("/api/leads?semResponsavel=true").json()["total"] == 0
    assert v1.get(f"/api/leads/{fila}").status_code == 404
    assert v1.put(f"/api/leads/{fila}", {"razaoSocial": "Peguei"}).status_code == 404
    assert v1.post(f"/api/leads/{fila}/converter").status_code == 404
    assert v1.delete(f"/api/leads/{fila}").status_code == 404
    assert v1.get("/api/leads/resumo").json()["semResponsavel"] == 0
    # Vendedor mandando null continua dono do próprio lead (não cria na fila).
    assert v1.post("/api/leads", {"razaoSocial": "Meu", "responsavelId": None}).json()["responsavel"]["id"] == v1.id

    # Gestor com time: vê a equipe dele e a fila, não o que é de fora.
    conta.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id})
    assert _razoes(gestor.get("/api/leads")) == ["Do V1", "Meu", "Na fila"]
    assert _razoes(gestor.get("/api/leads?semResponsavel=true")) == ["Na fila"]
    assert gestor.get(f"/api/leads/{fila}").status_code == 200
    assert gestor.get("/api/leads/resumo").json()["semResponsavel"] == 1

    # Regra nova (auditoria N-12): a fila é da gestão; o vendedor não a enxerga nem pela busca do CRM.
    assert v1.get("/api/crm/busca?q=Na fila").json()["leads"] == []
    achado = conta.get("/api/crm/busca?q=Na fila").json()["leads"][0]
    assert achado["responsavel"] is None and achado["podeAbrir"] is True
    assert gestor.get("/api/crm/busca?q=Na fila").json()["leads"][0]["podeAbrir"] is True


def test_filtro_resumo_e_edicao(conta):
    v1 = conta.novo_usuario("VENDEDOR")
    a = _na_fila(conta, "Fila A", interesse="Fibra")
    _na_fila(conta, "Fila B", interesse="Telefonia", status="DESCARTADO")
    do_v1 = criado(conta.post("/api/leads", {"razaoSocial": "Com dono", "responsavelId": v1.id, "interesse": "Fibra"}))
    # Sem mandar o campo, é o de sempre: fica de quem cria (não há rodízio).
    assert conta.post("/api/leads", {"razaoSocial": "Do admin"}).json()["responsavel"]["id"] == conta.usuario_id

    assert _razoes(conta.get("/api/leads?semResponsavel=true")) == ["Fila A", "Fila B"]
    assert _razoes(conta.get("/api/leads?semResponsavel=true&status=NOVO")) == ["Fila A"]
    assert _razoes(conta.get("/api/leads?semResponsavel=true&interesse=fibra")) == ["Fila A"]
    assert _razoes(conta.get("/api/leads?semResponsavel=true&ordem=nota")) == ["Fila A", "Fila B"]
    assert _razoes(conta.get(f"/api/leads?responsavelId={v1.id}")) == ["Com dono"]
    r = conta.get("/api/leads/resumo").json()
    assert r["total"] == 4 and r["semResponsavel"] == 2
    # A fila do resumo segue os filtros de busca/interesse/período, não o de responsável.
    assert conta.get("/api/leads/resumo?interesse=Fibra").json()["semResponsavel"] == 1
    assert conta.get(f"/api/leads/resumo?responsavelId={v1.id}").json() == {
        "total": 1, "novos": 1, "emContato": 0, "qualificados": 0, "convertidos": 0, "descartados": 0, "conversao": None,
        "semResponsavel": 2}
    r = conta.get("/api/leads/resumo?semResponsavel=true").json()
    assert r["total"] == 2 and r["novos"] == 1 and r["descartados"] == 1

    # Edição: sem mandar o campo mantém; null mandado pela gestão devolve à fila; id atribui.
    assert conta.put(f"/api/leads/{do_v1}", {"razaoSocial": "Com dono"}).json()["responsavel"]["id"] == v1.id
    assert conta.put(f"/api/leads/{a}", {"razaoSocial": "Fila A"}).json()["responsavel"] is None
    assert v1.put(f"/api/leads/{do_v1}", {"razaoSocial": "Com dono", "responsavelId": None}).json()["responsavel"]["id"] == v1.id
    assert conta.put(f"/api/leads/{do_v1}", {"razaoSocial": "Com dono", "responsavelId": None}).json()["responsavel"] is None
    assert v1.get(f"/api/leads/{do_v1}").status_code == 404
    assert conta.put(f"/api/leads/{do_v1}", {"razaoSocial": "Com dono", "responsavelId": v1.id}).json()["responsavel"]["id"] == v1.id
    # Lead da fila exclui normalmente (gestão).
    assert conta.delete(f"/api/leads/{a}").status_code == 204
    ev = eventos(conta, "lead.")
    assert ("lead.criado", None) in [(t, resp) for t, _, resp in ev]
    assert [d["responsavelId"] for t, d, _ in ev if t == "lead.atualizado" and d["id"] == do_v1] == [v1.id, v1.id, None, v1.id]


def test_atribuicao_em_massa(conta, nova_conta):
    gestor, v1, v2 = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    ids = [_na_fila(conta, f"Fila {i}") for i in range(3)]
    do_v2 = criado(v2.post("/api/leads", {"razaoSocial": "Do V2"}))
    outra = nova_conta()
    de_outra_empresa = _na_fila(outra, "Fila da outra empresa")

    assert v1.post("/api/leads/atribuir", {"ids": ids, "responsavelId": v1.id}).status_code == 403
    assert conta.post("/api/leads/atribuir", {"ids": [], "responsavelId": v1.id}).json() == {"erro": "Selecione pelo menos um lead."}
    assert conta.post("/api/leads/atribuir", {"ids": ids}).json() == {"erro": "Escolha o responsável."}
    r = conta.post("/api/leads/atribuir", {"ids": list(range(1, 502)), "responsavelId": v1.id})
    assert r.status_code == 400 and r.json() == {"erro": "No máximo 500 leads por vez."}
    assert conta.post("/api/leads/atribuir", {"ids": ids, "responsavelId": 999999}).json() == {"erro": "Responsável não encontrado."}

    antes = len(eventos(conta, "lead.atualizado"))
    # Dois da fila + um que já tem dono + um de outra empresa (inexistente aqui) + repetido.
    r = conta.post("/api/leads/atribuir", {"ids": [ids[0], ids[1], ids[0], do_v2, de_outra_empresa], "responsavelId": v1.id})
    assert r.status_code == 200, r.text
    assert r.json() == {"atribuidos": 3, "ignorados": 1, "responsavel": {"id": v1.id, "nome": r.json()["responsavel"]["nome"]}}
    assert _razoes(v1.get("/api/leads")) == ["Do V2", "Fila 0", "Fila 1"]
    assert _razoes(v2.get("/api/leads")) == []
    assert _razoes(conta.get("/api/leads?semResponsavel=true")) == ["Fila 2"]
    novos = eventos(conta, "lead.atualizado")[antes:]
    assert sorted(d["id"] for _, d, _ in novos) == sorted([ids[0], ids[1], do_v2])
    assert all(d["responsavelId"] == v1.id and resp == v1.id for _, d, resp in novos)
    # A outra empresa não foi tocada.
    assert outra.get(f"/api/leads/{de_outra_empresa}").json()["responsavel"] is None
    # Repetir não publica de novo (já são dele).
    conta.post("/api/leads/atribuir", {"ids": [ids[0]], "responsavelId": v1.id})
    assert len(eventos(conta, "lead.atualizado")) == antes + 3

    # Gestor com time: atribui a fila para a equipe; não mexe no lead de fora nem escolhe alguém de fora.
    conta.put(f"/api/usuarios/{v2.id}", {"gestorId": gestor.id})
    assert gestor.post("/api/leads/atribuir", {"ids": [ids[2]], "responsavelId": v1.id}).json() == {
        "erro": "Escolha alguém da sua equipe como responsável."}
    r = gestor.post("/api/leads/atribuir", {"ids": [ids[2], ids[0]], "responsavelId": v2.id}).json()
    assert r["atribuidos"] == 1 and r["ignorados"] == 1
    assert conta.get(f"/api/leads/{ids[2]}").json()["responsavel"]["id"] == v2.id
    assert conta.get(f"/api/leads/{ids[0]}").json()["responsavel"]["id"] == v1.id


def test_distribuir_pelo_rodizio(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    ids = [_na_fila(conta, f"Fila {i}") for i in range(4)]
    com_dono = criado(conta.post("/api/leads", {"razaoSocial": "Com dono", "responsavelId": v2.id}))

    assert v1.post("/api/leads/distribuir", {"ids": ids}).status_code == 403
    r = conta.post("/api/leads/distribuir", {"ids": ids})
    assert r.status_code == 400 and r.json() == {"erro": "Não há rodízio ativo. Configure em Configurações › Distribuição de leads."}
    assert conta.put("/api/distribuicao", [{"campo": "ORIGEM", "valor": "Site", "usuarios": [v1.id, v2.id]}]).status_code == 200
    # Com rodízio ligado, pedir a fila de propósito continua indo para a fila.
    do_site = [_na_fila(conta, f"Site {i}", origem="Site") for i in range(3)]

    r = conta.post("/api/leads/distribuir", {"ids": ids[:2] + do_site + [com_dono]}).json()
    assert r == {"distribuidos": 3, "semRegra": 2, "ignorados": 1}
    # Anda na ordem de chegada: V1, V2, V1.
    assert [conta.get(f"/api/leads/{i}").json()["responsavel"]["id"] for i in do_site] == [v1.id, v2.id, v1.id]
    assert conta.get(f"/api/leads/{com_dono}").json()["responsavel"]["id"] == v2.id
    assert conta.get("/api/leads/resumo").json()["semResponsavel"] == 4
    assert [d["id"] for t, d, _ in eventos(conta, "lead.atualizado")] == do_site


def test_importacao_com_sem_responsavel(cliente, nova_conta):
    precisa_de(cliente, "/api/integracao/v1/leads", "/api/chaves")
    a = nova_conta()
    v1 = a.novo_usuario("VENDEDOR")
    com = ComChave(cliente, nova_chave(a))

    r = com.post("/api/integracao/v1/leads", [
        {"codigoExterno": "F-1", "razaoSocial": "Fila um", "responsavel": "sem responsavel"},
        {"codigoExterno": "F-2", "razaoSocial": "Fila dois", "responsavel": " Sem Responsável "},
        {"codigoExterno": "F-3", "razaoSocial": "Fila três", "responsavel": "nenhum"},
        {"codigoExterno": "F-4", "razaoSocial": "Fila quatro", "responsavel": "-"},
        {"codigoExterno": "D-1", "razaoSocial": "De quem envia"},
        {"codigoExterno": "D-2", "razaoSocial": "Do vendedor", "responsavel": v1.email},
    ]).json()
    assert r["criados"] == 6 and r["erros"] == 0, r
    por_codigo = {l["codigoExterno"]: l for l in a.get("/api/leads").json()["itens"]}
    assert all(por_codigo[c]["responsavel"] is None for c in ("F-1", "F-2", "F-3", "F-4"))
    assert por_codigo["D-1"]["responsavel"]["id"] == a.usuario_id  # vazio continua sendo "quem envia"
    assert por_codigo["D-2"]["responsavel"]["id"] == v1.id
    assert a.get("/api/leads/resumo").json()["semResponsavel"] == 4

    # Atualização: vazio mantém (na fila ou com dono); "sem responsavel" devolve à fila; nome atribui.
    r = com.post("/api/integracao/v1/leads", [
        {"codigoExterno": "F-1", "telefone": "11 4000-0000"},
        {"codigoExterno": "D-2", "telefone": "11 4000-0001"},
        {"codigoExterno": "D-1", "responsavel": "Sem responsavel"},
        {"codigoExterno": "F-2", "responsavel": v1.email},
    ]).json()
    assert r["atualizados"] == 4 and r["erros"] == 0, r
    por_codigo = {l["codigoExterno"]: l for l in a.get("/api/leads").json()["itens"]}
    assert por_codigo["F-1"]["responsavel"] is None and por_codigo["F-1"]["telefone"] == "11 4000-0000"
    assert por_codigo["D-2"]["responsavel"]["id"] == v1.id
    assert por_codigo["D-1"]["responsavel"] is None
    assert por_codigo["F-2"]["responsavel"]["id"] == v1.id

    # Planilha: a coluna Responsável aceita o mesmo valor; vendedor não importa para a fila.
    precisa_de(cliente, "/api/importacao/leads")
    csv = "Código externo;Razão social;Responsável\nP-1;Planilha na fila;Sem responsável\nP-2;Planilha de quem importa;\n"
    r = importar(a, "/api/importacao/leads", csv.encode("utf-8")).json()
    assert r["criados"] == 2 and r["erros"] == 0, r
    por_codigo = {l["codigoExterno"]: l for l in a.get("/api/leads").json()["itens"]}
    assert por_codigo["P-1"]["responsavel"] is None and por_codigo["P-2"]["responsavel"]["id"] == a.usuario_id
    r = importar(v1, "/api/importacao/leads", "Código externo;Razão social;Responsável\nP-3;Do vendedor;nenhum\n".encode("utf-8")).json()
    assert r["erros"] == 1 and r["itens"][0]["erro"] == "Só administrador ou gestor pode importar lead sem responsável."
    assert v1.get("/api/leads?q=P-3").json()["total"] == 0


def test_conversao_de_lead_da_fila(conta):
    precisa_rota(conta, "/api/oportunidades")
    gestor = conta.novo_usuario("GESTOR")
    lead = _na_fila(conta, "Mercado da Fila", cnpj="11.222.333/0001-44", contatoNome="Joana", interesse="Fibra")

    r = gestor.post(f"/api/leads/{lead}/converter", {"valor": 1000})
    assert r.status_code == 200, r.text
    op = r.json()
    # A oportunidade (e o lead, a empresa e o contato) fica de quem converteu.
    assert op["responsavel"]["id"] == gestor.id and op["leadId"] == lead
    l = conta.get(f"/api/leads/{lead}").json()
    assert l["status"] == "CONVERTIDO" and l["responsavel"]["id"] == gestor.id and l["oportunidadeId"] == op["id"]
    assert conta.get("/api/leads/resumo").json()["semResponsavel"] == 0
    convertido = [(d, resp) for t, d, resp in eventos(conta, "lead.convertido")]
    assert convertido[0][0]["responsavelId"] == gestor.id and convertido[0][1] == gestor.id


def test_isolamento_entre_empresas(nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    va = a.novo_usuario("VENDEDOR")
    da_a = _na_fila(a, "Fila da A")
    da_b = _na_fila(b, "Fila da B")

    assert _razoes(a.get("/api/leads?semResponsavel=true")) == ["Fila da A"]
    assert _razoes(b.get("/api/leads?semResponsavel=true")) == ["Fila da B"]
    assert a.get("/api/leads/resumo").json()["semResponsavel"] == 1
    assert b.get("/api/leads/resumo").json()["semResponsavel"] == 1
    assert b.get(f"/api/leads/{da_a}").status_code == 404
    assert b.post(f"/api/leads/{da_a}/converter").status_code == 404

    # A B não atribui lead da A, nem para usuário da A; a A não usa a fila da B.
    r = b.post("/api/leads/atribuir", {"ids": [da_a], "responsavelId": b.usuario_id}).json()
    assert r["atribuidos"] == 0 and r["ignorados"] == 1
    assert b.post("/api/leads/atribuir", {"ids": [da_b], "responsavelId": va.id}).json() == {"erro": "Responsável não encontrado."}
    assert a.put("/api/distribuicao", [{"usuarios": [va.id]}]).status_code == 200
    assert a.post("/api/leads/distribuir", {"ids": [da_a, da_b]}).json() == {"distribuidos": 1, "semRegra": 0, "ignorados": 1}
    assert a.get(f"/api/leads/{da_a}").json()["responsavel"]["id"] == va.id
    assert b.get(f"/api/leads/{da_b}").json()["responsavel"] is None
    assert b.get("/api/leads/resumo").json()["semResponsavel"] == 1
