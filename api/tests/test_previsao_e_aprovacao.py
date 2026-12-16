"""Previsão de vendas com ajuste do gestor, aprovação de desconto e inspeção do pipeline.
(Porte das partes de vendas do PrevisaoEAprovacaoTest; rodízio, pontuação e matriz são do grupo de clientes.)"""
import calendar
import datetime as dt

from apoio_vendas import etapas, eventos, nova_op, por_no_time


def test_previsao_com_categorias_e_ajuste_do_gestor(conta):
    g, v = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR")
    hoje = dt.date.today()
    mes = hoje.strftime("%Y-%m")
    dia = str(hoje.replace(day=min(hoje.day + 1, calendar.monthrange(hoje.year, hoje.month)[1])))
    c = nova_op(v, "Compromisso", valor=10000, previsaoFechamento=dia)
    m = nova_op(v, "Melhor", valor=5000, previsaoFechamento=dia)
    nova_op(v, "Pipe", valor=2000, previsaoFechamento=dia)
    fora = nova_op(v, "Fora", valor=9999, previsaoFechamento=dia)
    ganha = nova_op(v, "Ganha", valor=3000)
    nova_op(v, "Sem data", valor=1)
    v.post(f"/api/oportunidades/{ganha}/ganhar")

    r = v.put(f"/api/oportunidades/{c}/categoria", {"categoria": "XYZ"})
    assert r.status_code == 400 and r.json() == {"erro": "Categoria inválida."}
    assert v.put(f"/api/oportunidades/{c}/categoria", {}).status_code == 400
    assert v.put(f"/api/oportunidades/{c}/categoria", {"categoria": "COMPROMISSO"}).json()["categoria"] == "COMPROMISSO"
    v.put(f"/api/oportunidades/{m}/categoria", {"categoria": "MELHOR_CASO"})
    v.put(f"/api/oportunidades/{fora}/categoria", {"categoria": "OMITIDA"})
    assert v.get(f"/api/oportunidades/{fora}").json()["historico"][0]["texto"] == 'Mudou a previsão para "Fora da previsão".'
    assert v.put(f"/api/oportunidades/{ganha}/categoria", {"categoria": "COMPROMISSO"}).status_code == 409
    conta.put(f"/api/metas/{mes}", [{"usuarioId": v.id, "metaValor": 20000}])

    p = v.get(f"/api/previsao?mes={mes}").json()
    assert p["podeAjustar"] is False and p["mes"] == mes and len(p["vendedores"]) == 1
    linha = p["vendedores"][0]
    assert linha["vendedor"]["id"] == v.id and linha["meta"] == 20000
    assert (linha["ganho"], linha["compromisso"], linha["melhorCaso"], linha["pipeline"]) == (3000, 10000, 5000, 2000)
    assert linha["previsao"] == 13000 and linha["previsaoFinal"] == 13000 and linha["pctMeta"] == 65 and linha["abertas"] == 3
    assert linha["ajuste"] is None and linha["ajustadoPor"] is None
    assert p["semPrevisao"] == 1 and len(p["oportunidades"]) == 4
    assert p["total"]["vendedor"] is None and p["total"]["previsaoFinal"] == 13000 and p["total"]["pctMeta"] == 65

    # Vendedor não ajusta; gestor com equipe só ajusta a equipe; admin ajusta.
    url = f"/api/previsao/{mes}/ajustes/{v.id}"
    assert v.put(url, {"valor": 1}).status_code == 403
    outro = conta.novo_usuario("VENDEDOR")
    por_no_time(conta, g, outro)
    r = g.put(url, {"valor": 1})
    assert r.status_code == 404 and r.json() == {"erro": "Usuário não encontrado."}
    assert conta.put(url, {"valor": -1}).json() == {"erro": "O ajuste não pode ser negativo."}
    r = conta.put(url, {"valor": 11000, "observacao": " Cliente pediu mais prazo "})
    assert r.status_code == 204 and r.content == b""
    lv = next(x for x in conta.get(f"/api/previsao?mes={mes}").json()["vendedores"] if x["vendedor"]["id"] == v.id)
    assert lv["previsao"] == 13000 and lv["previsaoFinal"] == 11000 and lv["ajuste"] == 11000 and lv["pctMeta"] == 55
    assert lv["observacaoAjuste"] == "Cliente pediu mais prazo" and lv["ajustadoPor"]["id"] == conta.usuario_id
    assert conta.put(url, {"valor": 12000}).status_code == 204  # ajusta de novo o mesmo
    conta.put(url, {})
    assert conta.get(f"/api/previsao?mes={mes}&responsavelId={v.id}").json()["total"]["previsaoFinal"] == 13000
    assert conta.get("/api/previsao?mes=2026-13").json() == {"erro": "Mês inválido (use AAAA-MM)."}
    # Outro mês: as abertas deste mês não entram.
    assert conta.get("/api/previsao?mes=2020-01").json()["oportunidades"] == []


def test_previsao_e_isolada_entre_empresas(nova_conta):
    a, b = nova_conta(), nova_conta()
    va = a.novo_usuario("VENDEDOR")
    hoje = dt.date.today()
    nova_op(va, "Da A", valor=500, previsaoFechamento=str(hoje))
    mes = hoje.strftime("%Y-%m")
    assert b.put(f"/api/previsao/{mes}/ajustes/{va.id}", {"valor": 5}).status_code == 404
    pb = b.get("/api/previsao").json()
    assert pb["oportunidades"] == [] and pb["vendedores"] == [] and pb["podeAjustar"] is True


def test_aprovacao_de_desconto(conta):
    g, v = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR")
    conta.put("/api/empresa/descontos", {"vendedor": 10, "gestor": 20})

    def itens(op, pct):
        return v.put(f"/api/oportunidades/{op}/itens", {"prazoMeses": 12, "itens": [
            {"descricao": "Link 1GB", "quantidade": 1, "precoMensal": 1000, "descontoPct": pct}]})

    op = nova_op(v, "Link")
    assert itens(op, 25).status_code == 200
    d = v.get(f"/api/oportunidades/{op}").json()
    assert d["oportunidade"]["aprovacao"] == "PENDENTE" and d["oportunidade"]["aprovacaoDesconto"] == 25
    assert d["historico"][0]["texto"] == "Pediu aprovação de desconto de 25% (limite 10%)."
    r = v.get(f"/api/oportunidades/{op}/proposta")
    assert r.status_code == 409
    assert r.json() == {"erro": "Desconto de 25% aguardando aprovação do gestor. A proposta sai depois de aprovada."}
    # Auditoria N-21: com o desconto pendente a venda não fecha (antes, ganhar contornava a alçada).
    r = v.post(f"/api/oportunidades/{op}/ganhar")
    assert r.status_code == 409 and r.json() == {
        "erro": "Falta a aprovação do desconto de 25%: a venda só pode ser marcada como ganha depois que o gestor aprovar."}
    assert conta.post(f"/api/oportunidades/{op}/ganhar").status_code == 409  # nem a gestão, sem decidir o desconto
    assert v.get(f"/api/oportunidades/{op}").json()["oportunidade"]["status"] == "ABERTA"
    assert [o["id"] for o in conta.get("/api/aprovacoes").json()] == [op]
    assert v.get("/api/aprovacoes").status_code == 403
    assert conta.get("/api/notificacoes").json()["aprovacoes"] == 1

    # Vendedor não decide; recusa exige motivo; gestor não aprova acima de 20%.
    assert v.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": True}).status_code == 403
    r = conta.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": False})
    assert r.status_code == 400 and r.json() == {"erro": "Diga o motivo da recusa."}
    por_no_time(conta, g, v)
    r = g.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": True})
    assert r.status_code == 403 and r.json() == {"erro": "Desconto de 25% passa do seu limite (20%). Só o administrador aprova."}
    r = conta.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": False, "observacao": "Máximo 15%"})
    assert r.json()["aprovacao"] == "RECUSADA" and r.json()["aprovacaoObs"] == "Máximo 15%"
    assert "Desconto recusado: Máximo 15%" in str(v.get("/api/notificacoes").json()["itens"])
    assert v.get(f"/api/oportunidades/{op}/proposta").json() == {"erro": "Desconto recusado: Máximo 15%. Ajuste os itens da proposta."}
    assert conta.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": True}).status_code == 409
    r = v.post(f"/api/oportunidades/{op}/ganhar")  # desconto recusado também não fecha
    assert r.status_code == 409 and r.json()["erro"].startswith("O desconto desta proposta foi recusado (Máximo 15%)")

    # Volta para 15%: pede de novo; gestor (até 20%) aprova; a proposta sai; baixar o desconto mantém aprovado.
    itens(op, 15)
    assert v.get(f"/api/oportunidades/{op}").json()["oportunidade"]["aprovacao"] == "PENDENTE"
    assert g.post(f"/api/oportunidades/{op}/aprovacao", {"aprovar": True, "observacao": "ok"}).status_code == 200
    assert v.get(f"/api/oportunidades/{op}/proposta").status_code == 200
    itens(op, 12)
    assert v.get(f"/api/oportunidades/{op}").json()["oportunidade"]["aprovacao"] == "APROVADA"
    # Dentro do limite do vendedor: nada a aprovar.
    op2 = nova_op(v, "Outra")
    itens(op2, 10)
    assert v.get(f"/api/oportunidades/{op2}").json()["oportunidade"]["aprovacao"] is None
    tipos = [e["tipo"] for e in eventos(conta, "proposta.%")]
    assert tipos[0] == "proposta.criada" and "proposta.atualizada" in tipos
    # Aprovado (ou dentro do limite), a venda fecha normalmente.
    assert v.post(f"/api/oportunidades/{op}/ganhar").status_code == 200
    assert v.post(f"/api/oportunidades/{op2}/ganhar").status_code == 200


def test_inspecao_do_pipeline(nova_conta):
    a = nova_conta()
    v = a.novo_usuario("VENDEDOR")
    e = etapas(a)
    hoje = dt.date.today()
    op = nova_op(v, "Link", valor=1000, previsaoFechamento=str(hoje + dt.timedelta(days=5)))
    v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": e[2]})
    v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": e[1]})
    v.put(f"/api/oportunidades/{op}", {"titulo": "Link", "valor": 1500, "etapaId": e[1],
                                       "previsaoFechamento": str(hoje + dt.timedelta(days=20))})
    v.post(f"/api/oportunidades/{op}/ganhar")
    i = v.get("/api/relatorios/inspecao").json()
    assert i["de"] == str(hoje - dt.timedelta(days=6)) and i["ate"] == str(hoje) and i["cortado"] is False
    assert [x["tipo"] for x in reversed(i["eventos"])] == ["CRIADA", "AVANCOU", "VOLTOU", "VALOR_SUBIU", "ESCORREGOU", "GANHA"]
    assert i["resumo"]["VALOR_SUBIU"] == {"quantidade": 1, "valor": 500}
    assert list(i["resumo"]) == ["CRIADA", "AVANCOU", "VOLTOU", "VALOR_SUBIU", "ESCORREGOU", "GANHA"]
    avancou = next(x for x in i["eventos"] if x["tipo"] == "AVANCOU")
    assert avancou["antes"] == "Prospecção" and avancou["depois"] == "Proposta" and avancou["oportunidade"] == {"id": op, "nome": "Link"}
    assert avancou["responsavel"]["id"] == v.id and avancou["usuario"]["id"] == v.id and avancou["valorDepois"] == 1000
    # Datas trocadas são aceitas; outro vendedor não vê; outra empresa não vê; gestão vê.
    assert len(v.get(f"/api/relatorios/inspecao?de={hoje}&ate={hoje - dt.timedelta(days=2)}").json()["eventos"]) == 6
    assert a.novo_usuario("VENDEDOR").get("/api/relatorios/inspecao").json()["eventos"] == []
    assert nova_conta().get("/api/relatorios/inspecao").json()["eventos"] == []
    assert len(a.get(f"/api/relatorios/inspecao?responsavelId={v.id}").json()["eventos"]) == 6
    # Oportunidade excluída some da inspeção.
    a.delete(f"/api/oportunidades/{op}")
    assert a.get("/api/relatorios/inspecao").json()["eventos"] == []
