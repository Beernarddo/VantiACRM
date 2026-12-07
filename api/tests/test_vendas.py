"""Oportunidades, atividades, painel, relatório e visão geral.
(Porte do VendasTest e das partes de oportunidade do PersonalizacaoTest e do IsolamentoEntreEmpresasTest.)"""
import datetime as dt
from decimal import Decimal

from apoio_vendas import contato, etapas, eventos, nova_op, organizacao, sql


def _agora(**delta) -> str:
    return (dt.datetime.now() + dt.timedelta(**delta)).replace(microsecond=0).isoformat()


def _titulos(r) -> list[str]:
    j = r.json()
    return [a["titulo"] for a in (j["itens"] if isinstance(j, dict) else j)]


def test_fluxo_de_venda_completo(conta):
    org = organizacao(conta, "Padaria Central", documento="12345678000190")
    pessoa = contato(conta, "Joana", org)
    r = conta.post("/api/oportunidades", {"titulo": "  Plano anual ", "valor": 1500, "contatoId": pessoa})
    assert r.status_code == 201
    op = r.json()["id"]
    assert r.json()["titulo"] == "Plano anual" and r.json()["categoria"] == "PIPELINE" and r.json()["extras"] == {}

    d = conta.get(f"/api/oportunidades/{op}").json()
    # Sem organização escolhida, herda a do contato.
    assert d["oportunidade"]["organizacao"] == {"id": org, "nome": "Padaria Central"}
    assert d["oportunidade"]["cnpj"] == "12345678000190"
    assert d["oportunidade"]["etapa"]["nome"] == "Prospecção"
    assert set(d) == {"oportunidade", "historico", "atividades", "etapas"}

    etapa3 = d["etapas"][2]["id"]
    assert conta.post(f"/api/oportunidades/{op}/etapa", {"etapaId": etapa3}).status_code == 200
    conta.post("/api/atividades", {"tipo": "LIGACAO", "resultadoLigacao": "ATENDEU", "oportunidadeId": op, "descricao": "Pediu proposta"})
    assert conta.post(f"/api/oportunidades/{op}/ganhar").status_code == 200

    d = conta.get(f"/api/oportunidades/{op}").json()
    assert d["oportunidade"]["status"] == "GANHA"
    textos = [h["texto"] for h in d["historico"]]
    assert len(textos) == 3  # criou, moveu, ganhou
    assert textos[0] == "Marcou como GANHA (R$\u00a01.500,00)."
    assert textos[1] == 'Moveu de "Prospecção" para "Proposta".'
    assert textos[2] == 'Criou a oportunidade em "Prospecção", valor R$\u00a01.500,00.'
    ligacao = d["atividades"][0]
    assert ligacao["concluida"] is True  # ligação registrada nasce concluída
    assert ligacao["titulo"] == "Ligação (atendeu)"
    assert ligacao["organizacao"]["id"] == org and ligacao["oportunidade"] == {"id": op, "nome": "Plano anual"}

    painel = conta.get("/api/painel").json()
    assert painel["ganhasMes"] == 1 and Decimal(str(painel["valorGanhoMes"])) == 1500 and painel["conversaoMes"] == 100
    # Venda ganha faz a empresa virar cliente.
    assert sql(conta, "select situacao from organizacoes where id = :i", i=org)[0]["situacao"] == "CLIENTE"

    tipos = [e["tipo"] for e in eventos(conta, "%")]
    for t in ("oportunidade.criada", "oportunidade.etapa_mudou", "oportunidade.ganha", "atividade.criada"):
        assert t in tipos
    criada = eventos(conta, "oportunidade.criada")[0]
    assert criada["responsavel_id"] == conta.usuario_id and criada["dados"]["id"] == op


def test_outra_empresa_nao_ve_nem_usa_nada_de_vendas(nova_conta):
    a, b = nova_conta(), nova_conta()
    org_a = organizacao(a, "Cliente secreto A")
    contato_a = contato(a, "Pessoa A", org_a)
    op_a = nova_op(a, "Negócio A", valor=999)
    ativ_a = a.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Tarefa A", "oportunidadeId": op_a}).json()["id"]
    etapa_a = etapas(a)[1]

    nao = {"erro": "Oportunidade não encontrado."}
    r = b.get(f"/api/oportunidades/{op_a}")
    assert r.status_code == 404 and r.json() == nao
    assert b.put(f"/api/oportunidades/{op_a}", {"titulo": "Hack"}).status_code == 404
    assert b.post(f"/api/oportunidades/{op_a}/ganhar").status_code == 404
    assert b.post(f"/api/oportunidades/{op_a}/perder", {"motivo": "x"}).status_code == 404
    assert b.post(f"/api/oportunidades/{op_a}/reabrir").status_code == 404
    assert b.put(f"/api/oportunidades/{op_a}/categoria", {"categoria": "COMPROMISSO"}).status_code == 404
    assert b.post(f"/api/atividades/{ativ_a}/concluir").status_code == 404
    assert b.put(f"/api/atividades/{ativ_a}", {"tipo": "TAREFA"}).status_code == 404
    assert b.delete(f"/api/oportunidades/{op_a}").status_code == 404
    assert b.delete(f"/api/atividades/{ativ_a}").status_code == 404
    assert b.get(f"/api/oportunidades/{op_a}/itens").status_code == 404

    # Usar registros de A como vínculo em registros de B
    assert b.post("/api/oportunidades", {"titulo": "X", "organizacaoId": org_a}).status_code == 400
    assert b.post("/api/oportunidades", {"titulo": "X", "contatoId": contato_a}).status_code == 400
    assert b.post("/api/oportunidades", {"titulo": "X", "etapaId": etapa_a}).status_code == 400
    assert b.post("/api/oportunidades", {"titulo": "X", "responsavelId": a.usuario_id}).status_code == 400
    assert b.post("/api/atividades", {"tipo": "NOTA", "oportunidadeId": op_a}).status_code == 404
    assert b.post("/api/atividades", {"tipo": "NOTA", "organizacaoId": org_a}).status_code == 400
    op_b = nova_op(b, "Negócio B")
    assert b.post(f"/api/oportunidades/{op_b}/etapa", {"etapaId": etapa_a}).status_code == 400

    # Listas e números
    assert b.get("/api/oportunidades?status=TODAS").json()["total"] == 1
    assert b.get("/api/oportunidades/resumo").json()["total"] == 1
    assert b.get("/api/atividades?filtro=sem-prazo").json()["total"] == 0
    assert b.get("/api/painel").json()["valorAberto"] == 0
    assert sum(len(c["oportunidades"]) for c in b.get("/api/oportunidades/quadro").json()) == 1
    assert len(b.get("/api/oportunidades/prioridades").json()) == 1
    assert b.get("/api/oportunidades/produtos").json() == []

    # Nada de B alterou A
    d = a.get(f"/api/oportunidades/{op_a}").json()
    assert d["oportunidade"]["titulo"] == "Negócio A" and d["oportunidade"]["status"] == "ABERTA"
    assert d["atividades"][0]["concluida"] is False


def test_vendedor_so_ve_a_propria_carteira(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    op_v1 = nova_op(conta, "Do V1", responsavelId=v1.id)
    op_v2 = nova_op(conta, "Do V2", responsavelId=v2.id)
    tarefa_v2 = conta.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Ligar", "responsavelId": v2.id}).json()["id"]

    lista = v1.get("/api/oportunidades").json()
    assert lista["total"] == 1 and lista["itens"][0]["id"] == op_v1
    assert v1.get(f"/api/oportunidades/{op_v2}").status_code == 404
    assert v1.post(f"/api/oportunidades/{op_v2}/ganhar").status_code == 404
    assert v1.post(f"/api/atividades/{tarefa_v2}/concluir").status_code == 404
    assert v1.post("/api/atividades", {"tipo": "NOTA", "oportunidadeId": op_v2}).status_code == 404
    # Pedir para ver a carteira de outro pelo filtro não adianta.
    assert v1.get(f"/api/oportunidades?responsavelId={v2.id}").json()["total"] == 1

    # Vendedor que tenta criar no nome de outro fica como responsável.
    criada = v1.post("/api/oportunidades", {"titulo": "Minha", "responsavelId": v2.id}).json()
    assert criada["responsavel"]["id"] == v1.id
    # E não troca o responsável ao editar.
    assert v1.put(f"/api/oportunidades/{criada['id']}", {"titulo": "Minha", "responsavelId": v2.id}).json()["responsavel"]["id"] == v1.id

    # Gestor e admin veem tudo; vendedor não exclui nem vê relatório.
    assert conta.get("/api/oportunidades").json()["total"] == 3
    r = v1.get("/api/relatorios/vendas?de=2026-01-01&ate=2026-12-31")
    assert r.status_code == 403 and r.json() == {"erro": "Você não tem permissão para isso."}
    assert v1.delete(f"/api/oportunidades/{op_v1}").status_code == 403
    assert conta.delete(f"/api/oportunidades/{op_v1}").status_code == 204
    assert conta.get(f"/api/oportunidades/{op_v1}").status_code == 404
    assert eventos(conta, "oportunidade.excluida")[0]["dados"]["id"] == op_v1


def test_regras_de_fechamento_e_validacao(conta):
    op = nova_op(conta, "X", valor=100)
    r = conta.post(f"/api/oportunidades/{op}/perder", {"motivo": " "})
    assert r.status_code == 400 and r.json() == {"erro": "Diga o motivo da perda."}
    assert conta.post(f"/api/oportunidades/{op}/perder", {"motivo": "Preço"}).status_code == 200
    etapa = etapas(conta)[1]
    r = conta.post(f"/api/oportunidades/{op}/etapa", {"etapaId": etapa})
    assert r.status_code == 409 and r.json() == {"erro": "Esta oportunidade está fechada. Reabra para mudar."}
    assert conta.post(f"/api/oportunidades/{op}/ganhar").status_code == 409
    assert conta.post(f"/api/oportunidades/{op}/reabrir").status_code == 200
    d = conta.get(f"/api/oportunidades/{op}").json()
    assert d["oportunidade"]["status"] == "ABERTA" and d["oportunidade"]["motivoPerda"] is None
    assert d["historico"][0]["texto"] == "Reabriu a oportunidade (estava perdida)."
    assert [e["tipo"] for e in eventos(conta, "oportunidade.%")] == ["oportunidade.criada", "oportunidade.perdida", "oportunidade.reaberta"]

    for corpo, msg in [({"titulo": "Neg", "valor": -5}, "O valor não pode ser negativo."),
                       ({"titulo": " "}, "Dê um título para a oportunidade."),
                       ({"titulo": "x" * 161}, "Título muito longo."),
                       ({"titulo": "x", "valor": 1.234}, "Valor inválido."),
                       ({"titulo": "x", "mensalidade": -1}, "A mensalidade não pode ser negativa."),
                       ({"titulo": "x", "tipo": "t" * 31}, "Tipo muito longo."),
                       ({"titulo": "x", "valor": "abc"}, "Dados inválidos.")]:
        r = conta.post("/api/oportunidades", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    assert conta.post(f"/api/oportunidades/{op}/etapa", {}).json() == {"erro": "Escolha a etapa do funil."}

    # Código externo é único na empresa.
    nova_op(conta, "Com código", codigoExterno="ABC-1")
    r = conta.post("/api/oportunidades", {"titulo": "Repetida", "codigoExterno": "ABC-1"})
    assert r.status_code == 409 and r.json() == {"erro": 'Já existe uma oportunidade com o código "ABC-1".'}


def test_edicao_registra_historico_e_eventos(conta):
    v = conta.novo_usuario("VENDEDOR", nome="Vera")
    org = organizacao(conta, "Hotel Azul")
    op = nova_op(conta, "Link", valor=100)
    r = conta.put(f"/api/oportunidades/{op}", {"titulo": "Link 1GB", "valor": 250.5, "responsavelId": v.id, "organizacaoId": org,
                                               "previsaoFechamento": "2027-01-15", "produto": "Link", "origem": " Site "})
    assert r.status_code == 200
    o = r.json()
    assert o["responsavel"]["id"] == v.id and o["origem"] == "Site" and o["previsaoFechamento"] == "2027-01-15"
    texto = conta.get(f"/api/oportunidades/{op}").json()["historico"][0]["texto"]
    assert texto == ('Alterou título para "Link 1GB"; valor de R$\u00a0100,00 para R$\u00a0250,50; responsável de '
                     f'{conta.eu["usuario"]["nome"]} para Vera; previsão de fechamento para 15/01/2027; '
                     "empresa para Hotel Azul; produto para Link.")
    ev = eventos(conta, "oportunidade.atualizada")
    assert len(ev) == 1 and ev[0]["responsavel_id"] == v.id
    # Gravar igual não gera histórico nem evento.
    conta.put(f"/api/oportunidades/{op}", {"titulo": "Link 1GB", "valor": 250.5, "organizacaoId": org,
                                           "previsaoFechamento": "2027-01-15", "produto": "Link", "origem": "Site"})
    assert len(conta.get(f"/api/oportunidades/{op}").json()["historico"]) == 2
    assert len(eventos(conta, "oportunidade.atualizada")) == 1


def test_tabela_do_crm_filtros_e_resumo(conta):
    org = organizacao(conta, "Mercado Bom Preço", documento="11222333000144")
    a = nova_op(conta, "Fibra", valor=1000, organizacaoId=org, produto="Link")
    b = nova_op(conta, "Telefonia", valor=500, produto="Voz", codigoExterno="EXT-9")
    nova_op(conta, "Sem organização", valor=200)
    conta.post(f"/api/oportunidades/{a}/ganhar")
    conta.post(f"/api/oportunidades/{b}/perder", {"motivo": "Preço"})

    assert conta.get("/api/oportunidades?q=sem").json()["total"] == 1  # busca inclui quem não tem empresa
    assert conta.get("/api/oportunidades?q=bom preço").json()["itens"][0]["id"] == a
    assert conta.get("/api/oportunidades?q=11.222.333").json()["total"] == 1
    assert conta.get("/api/oportunidades?q=ext-9").json()["itens"][0]["id"] == b
    assert conta.get("/api/oportunidades?status=ganha").json()["total"] == 1
    assert conta.get("/api/oportunidades?produto=voz").json()["total"] == 1
    assert conta.get(f"/api/oportunidades?etapaId={etapas(conta)[3]}").json()["total"] == 0
    hoje = dt.date.today()
    assert conta.get(f"/api/oportunidades?de={hoje}&ate={hoje}").json()["total"] == 3
    assert conta.get(f"/api/oportunidades?ate={hoje - dt.timedelta(days=1)}").json()["total"] == 0
    pag = conta.get("/api/oportunidades?pagina=1").json()
    assert pag["itens"] == [] and pag["pagina"] == 1 and pag["totalPaginas"] == 1 and pag["total"] == 3
    assert conta.get("/api/oportunidades?de=ontem").status_code == 400

    r = conta.get("/api/oportunidades/resumo").json()
    assert r == {"total": 3, "abertas": 1, "ganhas": 1, "perdidas": 1, "valorTotal": 1700, "valorAberto": 200,
                 "valorGanho": 1000, "conversao": 50}
    assert conta.get("/api/oportunidades/resumo?q=nada").json()["conversao"] is None
    assert conta.get("/api/oportunidades/produtos").json() == ["Link", "Voz"]


def test_filtros_de_atividades(conta):
    atrasada = conta.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Atrasada", "prazo": _agora(days=-1)}).json()["id"]
    conta.post("/api/atividades", {"tipo": "REUNIAO", "titulo": "Hoje", "prazo": _agora(minutes=5)})
    conta.post("/api/atividades", {"tipo": "EMAIL", "titulo": "Semana que vem", "prazo": _agora(days=7)})
    conta.post("/api/atividades", {"tipo": "NOTA", "descricao": "Cliente gosta de café"})
    conta.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Um dia"})

    assert _titulos(conta.get("/api/atividades?filtro=atrasadas")) == ["Atrasada"]
    if (dt.datetime.now() + dt.timedelta(minutes=5)).date() == dt.date.today():
        assert _titulos(conta.get("/api/atividades")) == ["Hoje"]
    assert _titulos(conta.get("/api/atividades?filtro=proximas")) == ["Semana que vem"]
    assert _titulos(conta.get("/api/atividades?filtro=sem-prazo")) == ["Um dia"]
    assert _titulos(conta.get("/api/atividades?filtro=concluidas")) == ["Nota"]
    painel = conta.get("/api/painel").json()
    assert painel["atividadesAtrasadas"] == 1
    assert [a["titulo"] for a in painel["minhasProximas"]][0] == "Atrasada" and len(painel["minhasProximas"]) == 3

    r = conta.post(f"/api/atividades/{atrasada}/concluir")
    assert r.json()["concluida"] is True and r.json()["atrasada"] is False
    assert _titulos(conta.get("/api/atividades?filtro=atrasadas")) == []
    assert "Atrasada" in _titulos(conta.get("/api/atividades?filtro=concluidas"))
    assert conta.post(f"/api/atividades/{atrasada}/concluir", {"concluida": False}).json()["concluida"] is False
    assert [e["dados"]["id"] for e in eventos(conta, "atividade.concluida")] == [atrasada]


def test_atividade_validacao_edicao_e_exclusao(conta):
    v, outro = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    for corpo, msg in [({}, "Escolha o tipo da atividade."), ({"tipo": "FESTA"}, "Dados inválidos."),
                       ({"tipo": "TAREFA", "titulo": "x" * 161}, "Título muito longo."),
                       ({"tipo": "TAREFA", "duracaoMin": 1441}, "Duração inválida."),
                       ({"tipo": "LIGACAO", "resultadoLigacao": "SUMIU"}, "Dados inválidos.")]:
        r = conta.post("/api/atividades", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    a = v.post("/api/atividades", {"tipo": "LIGACAO", "responsavelId": outro.id}).json()
    assert a["titulo"] == "Ligação" and a["concluida"] is False and a["responsavel"]["id"] == v.id
    # Resultado só vale para ligação; gestão troca o responsável.
    e = conta.put(f"/api/atividades/{a['id']}", {"tipo": "REUNIAO", "titulo": "Visita", "resultadoLigacao": "ATENDEU",
                                                 "responsavelId": outro.id, "concluida": True}).json()
    assert e["tipo"] == "REUNIAO" and e["resultadoLigacao"] is None and e["responsavel"]["id"] == outro.id and e["concluida"] is True
    assert v.get("/api/atividades?filtro=concluidas").json()["total"] == 0
    # Só quem criou (ou a gestão) exclui.
    r = outro.delete(f"/api/atividades/{a['id']}")
    assert r.status_code == 403 and r.json() == {"erro": "Só quem criou a atividade (ou um gestor) pode excluí-la."}
    assert conta.delete(f"/api/atividades/{a['id']}").status_code == 204
    assert [x["tipo"] for x in eventos(conta, "atividade.%")] == ["atividade.criada", "atividade.concluida", "atividade.excluida"]


def test_relatorio_por_vendedor(conta):
    v = conta.novo_usuario("VENDEDOR")
    op1, op2, op3 = nova_op(v, "1", valor=1000), nova_op(v, "2", valor=3000), nova_op(v, "3", valor=500)
    v.post(f"/api/oportunidades/{op1}/ganhar")
    v.post(f"/api/oportunidades/{op2}/ganhar")
    v.post(f"/api/oportunidades/{op3}/perder", {"motivo": "Preço"})
    v.post("/api/atividades", {"tipo": "LIGACAO", "resultadoLigacao": "ATENDEU"})

    hoje = dt.date.today()
    r = conta.get(f"/api/relatorios/vendas?de={hoje}&ate={hoje}").json()
    linha = next(x for x in r["vendedores"] if x["vendedor"]["id"] == v.id)
    assert linha == {"vendedor": {"id": v.id, "nome": linha["vendedor"]["nome"]}, "criadas": 3, "ganhas": 2, "valorGanho": 4000,
                     "perdidas": 1, "conversao": 67, "ticketMedio": 2000, "atividades": 1, "ligacoes": 1}
    assert r["vendedores"][0] == linha  # quem mais vendeu vem primeiro
    assert r["total"]["vendedor"] == {"id": None, "nome": "Total"}
    assert r["motivosPerda"] == [{"motivo": "Preço", "quantidade": 1, "valor": 500}]
    # Quebras e evolução: um dia só = um ponto, com tudo do período
    assert r["agrupamento"] == "DIA" and len(r["evolucao"]) == 1
    assert r["evolucao"][0] == {"inicio": str(hoje), "criadas": 3, "ganhas": 2, "perdidas": 1, "valorGanho": 4000}
    for quebra in ("porOrigem", "porProduto", "porTipo"):
        assert sum(x["ganhas"] for x in r[quebra]) == 2 and r[quebra][0]["vendedor"] == {"id": None, "nome": "(não informado)"}
    inicio = dt.date(hoje.year - (hoje.month < 12), hoje.month % 12 + 1, 1)  # 11 meses antes, dia 1
    ano = conta.get(f"/api/relatorios/vendas?de={inicio}&ate={hoje}").json()
    assert ano["agrupamento"] == "MES" and len(ano["evolucao"]) == 12
    sem = conta.get(f"/api/relatorios/vendas?de={hoje - dt.timedelta(days=60)}&ate={hoje}").json()
    assert sem["agrupamento"] == "SEMANA" and dt.date.fromisoformat(sem["evolucao"][0]["inicio"]).weekday() == 0
    assert conta.get(f"/api/relatorios/vendas?de={hoje}&ate=2020-01-01").json() == {"erro": "A data final é antes da inicial."}
    assert conta.get(f"/api/relatorios/vendas?de=2020-01-01&ate={hoje}").json() == {"erro": "Período máximo: 2 anos."}
    assert conta.get("/api/relatorios/vendas").json() == {"erro": "Informe o período."}


def test_visao_geral_respeita_empresa_e_carteira(nova_conta):
    a, b = nova_conta(), nova_conta()
    v = a.novo_usuario("VENDEDOR")
    op1 = nova_op(v, "V1", valor=1000)
    nova_op(v, "V2", valor=500)
    nova_op(a, "Do admin", valor=9000)
    v.post(f"/api/oportunidades/{op1}/ganhar")
    v.post("/api/atividades", {"tipo": "LIGACAO", "resultadoLigacao": "ATENDEU"})
    v.post("/api/atividades", {"tipo": "LIGACAO", "resultadoLigacao": "NAO_ATENDEU"})
    a.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Atrasada", "prazo": _agora(days=-2)})
    nova_op(b, "Outra empresa", valor=77777)

    tudo = a.get("/api/visao-geral").json()
    assert tudo["de"] is None and tudo["ate"] is None
    assert tudo["oportunidades"]["abertas"] == 2 and tudo["oportunidades"]["valorAberto"] == 9500
    assert tudo["oportunidades"]["valorPonderado"] == 950  # tudo na Prospecção (10%)
    assert tudo["oportunidades"]["ganhas"] == 1 and tudo["oportunidades"]["criadas"] == 3 and tudo["oportunidades"]["conversao"] == 100
    assert tudo["atividades"]["ligacoes"] == 2 and tudo["atividades"]["ligacoesAtendidas"] == 1 and tudo["atividades"]["atrasadas"] == 1
    assert {"chave": "LIGACAO", "quantidade": 2} in tudo["atividades"]["concluidasPorTipo"] and len(tudo["atividades"]["concluidasPorTipo"]) == 6
    assert len(tudo["oportunidades"]["abertasPorResponsavel"]) == 2 and len(tudo["oportunidades"]["porEtapa"]) == 4

    do_vendedor = v.get("/api/visao-geral?responsavelId=0").json()
    assert do_vendedor["oportunidades"]["valorAberto"] == 500 and do_vendedor["atividades"]["atrasadas"] == 0
    assert len(do_vendedor["oportunidades"]["abertasPorResponsavel"]) == 1
    assert a.get(f"/api/visao-geral?responsavelId={v.id}").json()["oportunidades"]["abertas"] == 1

    ontem = dt.date.today() - dt.timedelta(days=1)
    de_ontem = a.get(f"/api/visao-geral?de={ontem}&ate={ontem}").json()
    assert de_ontem["oportunidades"]["ganhas"] == 0 and de_ontem["atividades"]["concluidas"] == 0
    assert a.get("/api/visao-geral?de=2026-02-01&ate=2026-01-01").status_code == 400


def test_calendario_da_agenda(nova_conta):
    a, b = nova_conta(), nova_conta()
    v = a.novo_usuario("VENDEDOR")
    hoje = dt.date.today()
    dia10 = dt.datetime.combine(hoje.replace(day=10), dt.time(14, 0)).isoformat()
    a.post("/api/atividades", {"tipo": "REUNIAO", "titulo": "Reunião do admin", "prazo": dia10})
    v.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Tarefa do vendedor", "prazo": dia10})
    a.post("/api/atividades", {"tipo": "NOTA", "descricao": "Nota de hoje"})
    b.post("/api/atividades", {"tipo": "TAREFA", "titulo": "De outra empresa", "prazo": dia10})
    ini = hoje.replace(day=1)
    fim = (ini + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
    url = f"/api/atividades/calendario?de={ini}&ate={fim}"

    assert sorted(_titulos(a.get(url))) == ["Nota", "Reunião do admin", "Tarefa do vendedor"]
    assert _titulos(v.get(url)) == ["Tarefa do vendedor"]
    assert a.get("/api/atividades/calendario?de=2026-01-01&ate=2026-06-01").json() == {"erro": "Período máximo: 2 meses."}
    assert a.get("/api/atividades/calendario").json() == {"erro": "Período inválido."}


def test_trocar_funil_com_oportunidade_e_recusado(conta):
    """Parte de oportunidade do PersonalizacaoTest: com oportunidade, aplicar modelo não troca o funil."""
    sup = conta.suporte()
    assert sup.post("/api/empresa/segmento", {"segmento": "SERVICOS", "trocarFunil": True}).status_code == 200
    nova_op(conta, "Projeto X", valor=100)
    assert sup.post("/api/empresa/segmento", {"segmento": "GENERICO", "trocarFunil": True}).status_code == 409
    assert [e["nome"] for e in conta.get("/api/funil/etapas").json()] == ["Diagnóstico", "Proposta", "Negociação", "Contrato"]
    # Etapa com oportunidade (mesmo fechada) não sai do funil.
    ids = etapas(conta)
    r = conta.put("/api/funil/etapas", [{"id": ids[1], "nome": "Proposta", "probabilidade": 20}])
    assert r.status_code == 409


def test_campos_fixos_iguais_aos_do_funil(conta):
    """A lista de campos exigíveis do funil é uma cópia da deste módulo: as duas têm de ficar iguais."""
    from vantia.modulos.funil import servico as funil
    from vantia.modulos.oportunidade import campos

    assert campos.FIXOS == funil._CAMPOS_FIXOS and list(campos.FIXOS) == list(funil._CAMPOS_FIXOS)
    assert conta.get("/api/funil/etapas/campos").json()[:6] == [{"chave": k, "nome": v} for k, v in campos.FIXOS.items()]
