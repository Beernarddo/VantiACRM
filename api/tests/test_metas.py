"""Metas do mês e ranking pelo valor ganho. (Porte do MetasTest.)"""
import datetime as dt

from apoio_vendas import nova_op, por_no_time


def test_ranking_pelo_percentual_da_meta(nova_conta):
    a = nova_conta()
    v1, v2 = a.novo_usuario("VENDEDOR"), a.novo_usuario("VENDEDOR")
    mes = dt.date.today().strftime("%Y-%m")

    assert v1.put(f"/api/metas/{mes}", [{"usuarioId": v1.id, "metaValor": 1000}]).status_code == 403
    r = a.put(f"/api/metas/{mes}", [{"usuarioId": v1.id, "metaValor": 1000, "metaQuantidade": 2}, {"usuarioId": v2.id, "metaValor": 100}])
    assert r.status_code == 200 and r.json()["metaTotal"] == 1100

    op1, op2 = nova_op(v1, "Um", valor=500), nova_op(v2, "Dois", valor=100)
    v1.post(f"/api/oportunidades/{op1}/ganhar")
    v2.post(f"/api/oportunidades/{op2}/ganhar")

    r = v1.get(f"/api/metas?mes={mes}").json()
    assert r["podeEditar"] is False and r["mes"] == mes
    assert len(r["linhas"]) == 2  # admin fica fora do ranking
    primeiro, segundo = r["linhas"]
    assert primeiro["usuario"]["id"] == v2.id and primeiro["pctValor"] == 100 and primeiro["posicao"] == 1  # 100%
    assert primeiro["pctQuantidade"] is None and primeiro["metaQuantidade"] is None
    assert segundo == {"posicao": 2, "usuario": segundo["usuario"], "metaValor": 1000, "metaQuantidade": 2, "valorGanho": 500,
                       "ganhas": 1, "pctValor": 50, "pctQuantidade": 50}
    assert r["metaTotal"] == 1100 and r["ganhoTotal"] == 600 and r["pctTotal"] == 55

    # Meta vazia apaga; pessoa de outra empresa é recusada.
    a.put(f"/api/metas/{mes}", [{"usuarioId": v2.id, "metaValor": None}])
    assert a.get(f"/api/metas?mes={mes}").json()["metaTotal"] == 1000
    b = nova_conta()
    vb = b.novo_usuario("VENDEDOR")
    r = a.put(f"/api/metas/{mes}", [{"usuarioId": vb.id, "metaValor": 1}])
    assert r.status_code == 400 and r.json() == {"erro": "Pessoa fora da sua equipe."}
    assert a.put(f"/api/metas/{mes}", [{"usuarioId": v1.id, "metaValor": -1}]).json() == {"erro": "Meta inválida."}
    assert a.get("/api/metas?mes=2026-13").json() == {"erro": "Mês inválido (use AAAA-MM)."}
    assert b.get(f"/api/metas?mes={mes}").json()["linhas"][0]["usuario"]["id"] == vb.id
    assert b.get(f"/api/metas?mes={mes}").json()["ganhoTotal"] == 0
    # Administrador que vende entra no ranking.
    da = nova_op(a, "Do admin", valor=50)
    a.post(f"/api/oportunidades/{da}/ganhar")
    assert len(a.get("/api/metas").json()["linhas"]) == 3


def test_gestor_com_time_so_ve_e_define_o_time(conta):
    g, v1, fora = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    por_no_time(conta, g, v1)
    mes = dt.date.today().strftime("%Y-%m")
    assert {x["usuario"]["id"] for x in g.get("/api/metas").json()["linhas"]} == {g.id, v1.id}
    assert g.put(f"/api/metas/{mes}", [{"usuarioId": fora.id, "metaValor": 10}]).status_code == 400
    assert g.put(f"/api/metas/{mes}", [{"usuarioId": v1.id, "metaQuantidade": 3}]).json()["podeEditar"] is True
