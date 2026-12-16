"""O CRM próprio: cadastro do cliente, pós-venda, relacionamento, contatos e busca (como no Nexo).
(Porte de ClientesTest e de matrizEFiliais, mais contatos, validações e eventos.)"""
import datetime as dt

from apoio_clientes import criado, eventos, nomes, precisa_rota, rel


def test_cadastro_e_cnpj_unico(conta):
    cli = criado(conta.post("/api/organizacoes", {"nome": " Mercado Sol LTDA ", "nomeFantasia": "Mercado Sol",
                                                  "documento": "11.222.333/0001-44", "segmento": "Varejo", "uf": "sp"}))
    r = conta.post("/api/organizacoes", {"nome": "Outro", "documento": "11222333000144"})
    assert r.status_code == 409 and r.json() == {"erro": "Já existe um cliente com este CNPJ: Mercado Sol LTDA."}
    ficha = conta.get(f"/api/organizacoes/{cli}").json()
    o = ficha["organizacao"]
    assert o["nome"] == "Mercado Sol LTDA" and o["documento"] == "11222333000144" and o["uf"] == "SP"
    assert o["situacao"] == "PROSPECT" and o["clienteDesde"] is None and o["foraDaPeriodicidade"] is False
    assert o["responsavel"]["id"] == conta.usuario_id and o["extras"] == {}
    assert set(ficha) == {"organizacao", "podeEditar", "podeExcluir", "podeEditarPosVenda", "contatos", "relacionamentos", "alteracoes", "oportunidades",
                          "atividades", "matriz", "filiais", "grupo"}
    assert ficha["grupo"] is None and ficha["matriz"] is None and ficha["oportunidades"] == []
    # O próprio cadastro pode manter o CNPJ; mudar a situação fica no histórico.
    r = conta.put(f"/api/organizacoes/{cli}", {"nome": "Mercado Sol LTDA", "documento": "11222333000144", "situacao": "CLIENTE"})
    assert r.status_code == 200 and r.json()["clienteDesde"] == dt.date.today().isoformat()
    alt = conta.get(f"/api/organizacoes/{cli}").json()["alteracoes"][0]
    assert (alt["campo"], alt["antes"], alt["depois"]) == ("situacao", "PROSPECT", "CLIENTE")
    assert alt["autor"]["id"] == conta.usuario_id


def test_validacoes_do_cadastro(conta):
    for corpo, msg in [({}, "Informe a razão social."), ({"nome": "x" * 161}, "Razão social muito longa."),
                       ({"nome": "X", "uf": "SPA"}, "Use a sigla do estado (ex.: SP)."),
                       ({"nome": "X", "email": "a b"}, "E-mail inválido."),
                       ({"nome": "X", "situacao": "FALIDO"}, "Dados inválidos."),
                       ({"nome": "X", "responsavelId": 999999}, "Responsável não encontrado.")]:
        r = conta.post("/api/organizacoes", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    assert conta.get("/api/organizacoes/999999").json() == {"erro": "Cliente não encontrado."}
    assert conta.get("/api/organizacoes?situacao=XX").json() == {"erro": "Situação inválida."}


def test_venda_ganha_vira_cliente(conta):
    precisa_rota(conta, "/api/oportunidades")
    cli = criado(conta.post("/api/organizacoes", {"nome": "Mercado Sol LTDA"}))
    op = criado(conta.post("/api/oportunidades", {"titulo": "Link", "organizacaoId": cli, "valor": 100}))
    assert conta.post(f"/api/oportunidades/{op}/ganhar").status_code == 200
    depois = conta.get(f"/api/organizacoes/{cli}").json()
    assert depois["organizacao"]["situacao"] == "CLIENTE"
    assert depois["organizacao"]["clienteDesde"] == dt.date.today().isoformat()
    assert depois["alteracoes"][0]["campo"] == "situacao"
    assert len(depois["oportunidades"]) == 1 and depois["oportunidades"][0]["titulo"] == "Link"


def test_pos_venda_guarda_quem_mudou_o_que(conta):
    dono, outro = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    cli = criado(conta.post("/api/organizacoes", {"nome": "Cliente X", "responsavelId": dono.id}))
    pv = {"farol": "Amarelo", "periodicidade": "Mensal", "statusPosVenda": "6-Relacionamento/Rotina", "potencial": 5000,
          "share": 40, "quantidadePa": 12, "comentario": "Gosta de ligação"}
    r = outro.put(f"/api/organizacoes/{cli}/pos-venda", pv)  # vendedor que não é o responsável
    assert r.status_code == 403 and r.json() == {"erro": "Só o responsável pelo cliente ou o gestor dele altera o pós-venda."}
    assert dono.put(f"/api/organizacoes/{cli}/pos-venda", pv).status_code == 200
    # Mesmos valores (40 e 40.00 são o mesmo número): nada novo no histórico.
    assert dono.put(f"/api/organizacoes/{cli}/pos-venda", {**pv, "share": 40.00, "potencial": "5000.00"}).status_code == 200
    assert conta.put(f"/api/organizacoes/{cli}/pos-venda", {**pv, "farol": "Vermelho"}).status_code == 200
    r = conta.put(f"/api/organizacoes/{cli}/pos-venda", {**pv, "farol": "Azul"})
    assert r.status_code == 400 and r.json() == {"erro": "Farol inválido(a): Azul"}
    for campo, valor, msg in [("share", 101, "Share vai de 0 a 100."), ("potencial", -1, "Potencial inválido."),
                              ("potencial", 1.234, "Potencial inválido."), ("quantidadePa", -1, "Quantidade inválida.")]:
        assert conta.put(f"/api/organizacoes/{cli}/pos-venda", {**pv, campo: valor}).json() == {"erro": msg}

    f = conta.get(f"/api/organizacoes/{cli}").json()
    assert f["organizacao"]["farol"] == "Vermelho" and f["organizacao"]["share"] == 40
    assert f["organizacao"]["potencial"] == 5000 and f["organizacao"]["comentarioPosVenda"] == "Gosta de ligação"
    ultima = f["alteracoes"][0]
    assert (ultima["campo"], ultima["antes"], ultima["depois"]) == ("farol", "Amarelo", "Vermelho")
    assert len(f["alteracoes"]) == 8  # 7 campos na 1ª edição + farol na 2ª
    assert {a["campo"]: a["depois"] for a in f["alteracoes"][1:]}["potencial"] == "5000"
    assert outro.get(f"/api/organizacoes/{cli}").json()["podeEditarPosVenda"] is False
    assert dono.get(f"/api/organizacoes/{cli}").json()["podeEditarPosVenda"] is True


def test_relacionamento_atualiza_ultimo_contato(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    # Regra nova (auditoria R-03): só registra contato quem cuida do cliente; por isso o cliente é do v1.
    cli = criado(conta.post("/api/organizacoes", {"nome": "Cliente R", "responsavelId": v1.id}))
    outro_cli = criado(conta.post("/api/organizacoes", {"nome": "Outro cliente"}))
    contato_outro = criado(conta.post("/api/contatos", {"nome": "Pessoa do outro", "organizacaoId": outro_cli}))
    contato = criado(conta.post("/api/contatos", {"nome": "Joana", "organizacaoId": cli, "celular": "(11) 98888-7777",
                                                  "papelLegal": True, "papelCobranca": True}))
    ha10 = dt.date.today() - dt.timedelta(days=10)
    r1 = {**rel("Telefone", "Ligou pedindo upgrade", ha10), "motivo": "1-Oferta de Ampliação (Up-selling)", "contatoId": contato}
    assert v1.post(f"/api/organizacoes/{cli}/relacionamentos", r1).status_code == 201
    r2 = criado(v1.post(f"/api/organizacoes/{cli}/relacionamentos", rel("WhatsApp", "Mandou a proposta")))

    f = conta.get(f"/api/organizacoes/{cli}").json()
    assert f["organizacao"]["ultimoContato"] == dt.date.today().isoformat()
    assert len(f["relacionamentos"]) == 2
    assert f["contatos"][0]["papeis"] == ["Legal", "Cobrança"]
    primeiro = f["relacionamentos"][1]
    assert primeiro["contato"] == {"id": contato, "nome": "Joana"} and primeiro["autor"]["id"] == v1.id
    assert primeiro["meu"] is False and primeiro["editadoEm"] is None and primeiro["data"] == ha10.isoformat()
    assert v1.get(f"/api/organizacoes/{cli}").json()["relacionamentos"][0]["meu"] is True

    # Regras
    url = f"/api/organizacoes/{cli}/relacionamentos"
    assert v1.post(url, rel("Fax", "x")).json() == {"erro": "Escolha o tipo de contato."}
    amanha = dt.date.today() + dt.timedelta(days=1)
    assert v1.post(url, rel("Telefone", "x", amanha)).status_code == 400
    assert v1.post(url, rel("Telefone", "  ")).json() == {"erro": "Conte como foi o contato."}
    assert v1.post(url, {**rel("Telefone", "x"), "motivo": "Inventado"}).json() == {"erro": "Motivo inválido."}
    errado = v1.post(url, {**rel("Telefone", "x"), "contatoId": contato_outro})  # contato de outro cliente
    assert errado.status_code == 400 and errado.json() == {"erro": "Este contato não é deste cliente."}
    negado = v2.delete(f"/api/relacionamentos/{r2}")  # só quem registrou
    assert negado.status_code == 403 and negado.json() == {"erro": "Só quem registrou (ou o gestor do cliente) pode corrigir ou apagar."}
    # Regra nova: o vendedor que não cuida do cliente vê o histórico, mas não registra contato nele.
    alheio = v2.post(url, rel("Telefone", "x"))
    assert alheio.status_code == 403 and alheio.json() == {"erro": "Só o responsável pelo cliente ou o gestor dele registra contato neste cliente."}
    assert v2.put(f"/api/relacionamentos/{r2}", rel("Telefone", "x")).status_code == 403

    # Corrigir marca "editado"; apagar o de hoje faz o último contato voltar para 10 dias atrás.
    assert v1.put(f"/api/relacionamentos/{r2}", rel("E-mail", "Mandou a proposta por e-mail")).json() == {"ok": True}
    editado = conta.get(f"/api/organizacoes/{cli}").json()["relacionamentos"][0]
    assert editado["tipo"] == "E-mail" and editado["editadoEm"] is not None
    assert v1.delete(f"/api/relacionamentos/{r2}").status_code == 204
    assert conta.get(f"/api/organizacoes/{cli}").json()["organizacao"]["ultimoContato"] == ha10.isoformat()
    assert conta.delete("/api/relacionamentos/999999").json() == {"erro": "Registro não encontrado."}

    ev = eventos(conta, "relacionamento.")
    assert [e[0] for e in ev] == ["relacionamento.contato_registrado"] * 2
    assert ev[0][1]["organizacaoId"] == cli and ev[0][1]["tipo"] == "Telefone" and ev[0][1]["usuarioId"] == v1.id
    assert ev[0][2] == v1.id  # o dono do evento é o responsável pelo cliente (não vai mais para todo mundo)


def test_filtros_da_carteira_como_no_pos_venda(conta):
    semanal = criado(conta.post("/api/organizacoes", {"nome": "Semanal atrasado"}))
    mensal = criado(conta.post("/api/organizacoes", {"nome": "Mensal em dia"}))
    criado(conta.post("/api/organizacoes", {"nome": "Sem farol nunca contatado"}))
    conta.put(f"/api/organizacoes/{semanal}/pos-venda", {"farol": "Vermelho", "periodicidade": "Semanal"})
    conta.put(f"/api/organizacoes/{mensal}/pos-venda", {"farol": "Verde", "periodicidade": "Mensal"})
    ha10 = dt.date.today() - dt.timedelta(days=10)
    conta.post(f"/api/organizacoes/{semanal}/relacionamentos", rel("Telefone", "a", ha10))
    conta.post(f"/api/organizacoes/{mensal}/relacionamentos", rel("Telefone", "b", ha10))

    assert nomes(conta.get("/api/organizacoes?farol=Vermelho")) == ["Semanal atrasado"]
    assert nomes(conta.get("/api/organizacoes?farol=SEM")) == ["Sem farol nunca contatado"]
    assert nomes(conta.get("/api/organizacoes?foraDaPeriodicidade=true")) == ["Semanal atrasado"]
    assert nomes(conta.get("/api/organizacoes?semContato30=true")) == ["Sem farol nunca contatado"]
    assert nomes(conta.get(f"/api/organizacoes?responsavelId={conta.usuario_id}&situacao=prospect&q=mensal")) == ["Mensal em dia"]
    lista = conta.get("/api/organizacoes").json()
    assert (lista["total"], lista["pagina"], lista["totalPaginas"]) == (3, 0, 1)
    assert nomes(conta.get("/api/organizacoes")) == ["Mensal em dia", "Sem farol nunca contatado", "Semanal atrasado"]

    r = conta.get("/api/organizacoes/resumo").json()
    assert r == {"total": 3, "porFarol": {"Verde": 1, "Amarelo": 0, "Vermelho": 1, "SEM": 1},
                 "porSituacao": {"PROSPECT": 3, "CLIENTE": 0, "INATIVO": 0}, "semContato30": 1, "foraDaPeriodicidade": 1}


def test_buscar_acha_por_telefone_cnpj_e_mostra_dono_do_lead(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    cli = criado(conta.post("/api/organizacoes", {"nome": "Padaria Central", "documento": "12.345.678/0001-90",
                                                  "telefone": "(19) 3333-4444"}))
    conta.post("/api/contatos", {"nome": "Carla", "organizacaoId": cli, "celular": "(11) 98765-4321"})
    v2.post("/api/leads", {"razaoSocial": "Oficina do Zé", "telefone": "(21) 2222-1111", "cnpj": "99.888.777/0001-66",
                           "contatoNome": "Zé"})

    assert v1.get("/api/crm/busca?q=98765-4321").json()["contatos"][0]["nome"] == "Carla"
    assert v1.get("/api/crm/busca?q=1933334444").json()["clientes"][0]["nome"] == "Padaria Central"
    assert len(v1.get("/api/crm/busca?q=12345678").json()["clientes"]) == 1
    lead = v1.get("/api/crm/busca?q=2222-1111").json()["leads"][0]
    assert lead["razaoSocial"] == "Oficina do Zé" and lead["responsavel"]["id"] == v2.id
    assert lead["podeAbrir"] is False  # lead de outro vendedor: aparece, mas não abre
    assert set(lead) == {"id", "razaoSocial", "cnpj", "contatoNome", "telefone", "status", "responsavel", "podeAbrir"}
    # Regra nova (auditoria R-07): do lead alheio só sai que existe e de quem é, sem os dados de contato.
    assert (lead["cnpj"], lead["contatoNome"], lead["telefone"]) == (None, None, None)
    dele = v2.get("/api/crm/busca?q=99888777").json()["leads"][0]
    assert dele["podeAbrir"] is True and (dele["cnpj"], dele["contatoNome"]) == ("99888777000166", "Zé")
    assert v1.get("/api/crm/busca?q=p").json() == {"q": "p", "clientes": [], "leads": [], "contatos": []}
    assert v1.get("/api/crm/busca").json()["q"] == ""

    op = v1.get("/api/crm/opcoes").json()
    assert op["tipos"] == ["WhatsApp", "E-mail", "Telefone", "Reunião pessoal"] and len(op["motivos"]) == 8
    assert op["farois"] == ["Verde", "Amarelo", "Vermelho"]
    assert op["periodicidades"] == ["Diária", "Semanal", "Quinzenal", "Mensal", "Trimestral"]


def test_contatos_cadastro_busca_e_exclusao(conta):
    v = conta.novo_usuario("VENDEDOR")
    # Regra nova (auditoria R-03): só cadastra contato no cliente quem cuida dele; por isso o cliente é do v.
    cli = criado(conta.post("/api/organizacoes", {"nome": "Hotel Azul", "responsavelId": v.id}))
    assert v.post("/api/contatos", {"nome": " "}).json() == {"erro": "Informe o nome do contato."}
    assert v.post("/api/contatos", {"nome": "X", "ramal": "1" * 11}).json() == {"erro": "Ramal muito longo."}
    assert v.post("/api/contatos", {"nome": "X", "organizacaoId": 999999}).json() == {"erro": "Empresa não encontrada."}
    c = v.post("/api/contatos", {"nome": " Bia Souza ", "email": "bia@hotel.com", "telefone": "(11) 3333-0000",
                                 "celular": "11 97777-1234", "cargo": "Compras", "organizacaoId": cli,
                                 "responsavelId": conta.usuario_id, "papelInstalacao": True})
    assert c.status_code == 201
    c = c.json()
    assert c["nome"] == "Bia Souza" and c["organizacao"] == {"id": cli, "nome": "Hotel Azul"}
    assert c["responsavel"]["id"] == v.id  # vendedor é sempre o responsável pelo que cria
    assert c["papeis"] == ["Instalação"] and c["papelLegal"] is False and c["extras"] == {}
    criado(conta.post("/api/contatos", {"nome": "Ana Lima"}))

    assert nomes(v.get("/api/contatos")) == ["Ana Lima", "Bia Souza"]
    for q in ("bia", "97777-1234", "compras", "hotel azul", "BIA@HOTEL"):
        assert nomes(v.get("/api/contatos", params={"q": q})) == ["Bia Souza"], q
    assert v.get("/api/contatos?q=12").json()["total"] == 0  # menos de 3 dígitos não procura telefone

    # Regra nova: campo que NÃO vem fica como está (antes, mandar só o nome apagava o resto);
    # para limpar, manda-se o campo vazio/nulo.
    r = v.put(f"/api/contatos/{c['id']}", {"nome": "Bia S.", "cargo": "Diretora", "email": None, "organizacaoId": None})
    assert r.status_code == 200 and r.json()["organizacao"] is None and r.json()["email"] is None
    assert r.json()["telefone"] == "(11) 3333-0000" and r.json()["papeis"] == ["Instalação"]
    assert r.json()["responsavel"]["id"] == v.id
    r = conta.put(f"/api/contatos/{c['id']}", {"nome": "Bia S.", "organizacaoId": cli, "responsavelId": conta.usuario_id})
    assert r.json()["responsavel"]["id"] == conta.usuario_id
    ficha = v.get(f"/api/contatos/{c['id']}").json()
    assert set(ficha) == {"contato", "podeEditar", "podeExcluir", "oportunidades", "atividades"}
    assert ficha["contato"]["nome"] == "Bia S." and ficha["podeEditar"] is True and ficha["podeExcluir"] is False

    # Só a gestão exclui, e não com vínculo.
    assert v.delete(f"/api/contatos/{c['id']}").status_code == 403
    conta.post(f"/api/organizacoes/{cli}/relacionamentos", {**rel("Telefone", "oi"), "contatoId": c["id"]})
    assert conta.delete(f"/api/contatos/{c['id']}").status_code == 409
    assert conta.delete(f"/api/organizacoes/{cli}").status_code == 409
    rel_id = conta.get(f"/api/organizacoes/{cli}").json()["relacionamentos"][0]["id"]
    conta.delete(f"/api/relacionamentos/{rel_id}")
    assert conta.delete(f"/api/contatos/{c['id']}").status_code == 204
    assert conta.get(f"/api/contatos/{c['id']}").json() == {"erro": "Contato não encontrado."}
    assert v.delete(f"/api/organizacoes/{cli}").status_code == 403
    assert conta.delete(f"/api/organizacoes/{cli}").status_code == 204
    assert conta.get(f"/api/organizacoes/{cli}").status_code == 404

    tipos = [e[0] for e in eventos(conta, "contato.")]
    assert tipos == ["contato.criado", "contato.criado", "contato.atualizado", "contato.atualizado", "contato.excluido"]
    org = eventos(conta, "organizacao.")
    assert [e[0] for e in org] == ["organizacao.criada", "organizacao.excluida"]
    assert org[0][1] == {"id": cli, "nome": "Hotel Azul", "documento": None, "situacao": "PROSPECT",
                         "responsavelId": v.id} and org[0][2] == v.id
    aud = conta.suporte().get("/api/auditoria?acao=EXCLUSAO").json()["itens"]
    assert f"Cliente #{cli} Hotel Azul" in [i["detalhe"] for i in aud]


def test_matriz_e_filiais(conta):
    matriz = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Matriz"}))
    f1 = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Campinas"}))
    f2 = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Santos"}))
    assert conta.put(f"/api/organizacoes/{f1}/matriz", {"matrizId": matriz}).status_code == 200
    conta.put(f"/api/organizacoes/{f2}/matriz", {"matrizId": matriz})
    ciclo = conta.put(f"/api/organizacoes/{matriz}/matriz", {"matrizId": f1})
    assert ciclo.status_code == 400 and ciclo.json() == {"erro": '"Rede Sol Campinas" já é filial desta empresa.'}
    assert conta.put(f"/api/organizacoes/{matriz}/matriz", {"matrizId": matriz}).status_code == 400

    d = conta.get(f"/api/organizacoes/{matriz}").json()
    assert [f["nome"] for f in d["filiais"]] == ["Rede Sol Campinas", "Rede Sol Santos"]
    assert d["grupo"] == {"empresas": 3, "abertas": 0, "valorAberto": 0, "ganhas": 0, "valorGanho": 0}
    ficha_f1 = conta.get(f"/api/organizacoes/{f1}").json()
    assert ficha_f1["matriz"] == {"id": matriz, "nome": "Rede Sol Matriz"}
    assert (ficha_f1["alteracoes"][0]["campo"], ficha_f1["alteracoes"][0]["depois"]) == ("matriz", "Rede Sol Matriz")
    conta.put(f"/api/organizacoes/{f2}/matriz", {"matrizId": None})
    assert len(conta.get(f"/api/organizacoes/{matriz}").json()["filiais"]) == 1
    # Excluir a matriz solta as filiais.
    assert conta.delete(f"/api/organizacoes/{matriz}").status_code == 204
    assert conta.get(f"/api/organizacoes/{f1}").json()["matriz"] is None


def test_grupo_soma_as_oportunidades_das_filiais(conta):
    precisa_rota(conta, "/api/oportunidades")
    matriz = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Matriz"}))
    f1 = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Campinas"}))
    f2 = criado(conta.post("/api/organizacoes", {"nome": "Rede Sol Santos"}))
    for f in (f1, f2):
        conta.put(f"/api/organizacoes/{f}/matriz", {"matrizId": matriz})
    op = criado(conta.post("/api/oportunidades", {"titulo": "Link Campinas", "valor": 4000, "organizacaoId": f1}))
    conta.post(f"/api/oportunidades/{op}/ganhar")
    conta.post("/api/oportunidades", {"titulo": "Link Santos", "valor": 2500, "organizacaoId": f2})
    grupo = conta.get(f"/api/organizacoes/{matriz}").json()["grupo"]
    assert grupo == {"empresas": 3, "abertas": 1, "valorAberto": 2500, "ganhas": 1, "valorGanho": 4000}
