"""BI: consulta livre (linhas, colunas, valores, filtros), escopo por papel, análises salvas, Excel e chat."""
import io

from apoio_vendas import nova_op
from vantia.modulos.plano import servico as planos
from vantia.nucleo.db import como_sistema
from sqlalchemy import text


def _consulta(p, **corpo):
    r = p.post("/api/bi/consultar", {"fonte": "oportunidades", **corpo})
    assert r.status_code == 200, r.text
    return r.json()


def _base(conta):
    v = conta.novo_usuario("VENDEDOR", "Vera Vendedora")
    nova_op(conta, "A1", valor=100, origem="Site")
    nova_op(conta, "A2", valor=300, origem="Site")
    nova_op(conta, "A3", valor=50)
    nova_op(v, "V1", valor=1000, origem="Indicação")
    return v


def test_catalogo_e_consulta(conta):
    v = _base(conta)
    fontes = conta.get("/api/bi/fontes").json()
    assert [f["chave"] for f in fontes] == ["oportunidades", "leads", "atividades", "clientes", "contratos", "faturamento"]
    campos = {c["chave"]: c for c in fontes[0]["campos"]}
    assert campos["valor"]["tipo"] == "numero" and campos["status"]["rotulos"]["GANHA"] == "Ganha" and campos["criado_em"]["tipo"] == "data"

    r = _consulta(conta, linhas=["origem"], valores=[{"campo": "*"}, {"campo": "valor", "agg": "soma"}, {"campo": "valor", "agg": "media"}])
    assert r["nLinhas"] == 1 and [m["nome"] for m in r["medidas"]] == ["Registros", "Soma de Valor total", "Média de Valor total"]
    assert r["medidas"][1]["formato"] == "moeda" and r["medidas"][0]["formato"] == "numero"
    linhas = {x[0]: x[1:] for x in r["linhas"]}
    assert linhas == {"Site": [2, 400.0, 200.0], "Indicação": [1, 1000.0, 1000.0], None: [1, 50.0, 50.0]}
    assert r["geral"] == [4, 1450.0, 362.5] and r["cortado"] is False

    # Linhas x colunas, com totais vindos do banco; data agrupada por ano.
    r = _consulta(conta, linhas=["responsavel"], colunas=["origem"], valores=[{"campo": "valor", "agg": "soma"}])
    assert r["nLinhas"] == 1 and r["nColunas"] == 1 and len(r["linhas"]) == 3
    assert {t[0]: t[1] for t in r["totaisLinhas"]}["Vera Vendedora"] == 1000.0
    assert {t[0]: t[1] for t in r["totaisColunas"]} == {"Site": 400.0, "Indicação": 1000.0, None: 50.0}
    ano = _consulta(conta, linhas=["criado_em@ano"])
    assert len(ano["linhas"]) == 1 and len(ano["linhas"][0][0]) == 4 and ano["linhas"][0][1] == 4 and ano["dimensoes"][0]["nome"] == "Criada em (ano)"

    # Filtros: lista (com "sem valor"), faixa de número e de data.
    assert _consulta(conta, filtros=[{"campo": "origem", "valores": ["Site"]}])["geral"] == [2]
    assert _consulta(conta, filtros=[{"campo": "origem", "valores": [None, "Indicação"]}])["geral"] == [2]
    assert _consulta(conta, filtros=[{"campo": "valor", "min": 100, "max": 300}])["geral"] == [2]
    assert _consulta(conta, filtros=[{"campo": "criado_em", "de": "2000-01-01", "ate": "2000-12-31"}])["geral"] == [0]
    vals = conta.get("/api/bi/valores?fonte=oportunidades&campo=origem").json()
    assert vals[0] == {"valor": "Site", "nome": "Site", "quantidade": 2} and {x["nome"] for x in vals} == {"Site", "Indicação", "(sem valor)"}

    # O vendedor só agrega o que é dele, mesmo pedindo o mesmo recorte.
    assert _consulta(v, linhas=["origem"])["linhas"] == [["Indicação", 1]] and _consulta(v)["geral"] == [1]
    assert [x["nome"] for x in v.get("/api/bi/valores?fonte=oportunidades&campo=origem").json()] == ["Indicação"]


def test_so_aceita_o_que_esta_no_catalogo(conta):
    for corpo in ({"fonte": "usuarios"}, {"fonte": "oportunidades", "linhas": ["senha_hash"]},
                  {"fonte": "oportunidades", "linhas": ["valor"]}, {"fonte": "oportunidades", "linhas": ["origem@mes"]},
                  {"fonte": "oportunidades", "linhas": ["criado_em@seculo"]}, {"fonte": "oportunidades", "linhas": ["origem", "origem"]},
                  {"fonte": "oportunidades", "valores": [{"campo": "origem", "agg": "soma"}]},
                  {"fonte": "oportunidades", "valores": [{"campo": "valor", "agg": "drop table"}]},
                  {"fonte": "oportunidades", "filtros": [{"campo": "1=1; --", "valores": ["x"]}]},
                  {"fonte": "oportunidades", "linhas": ["origem", "tipo", "produto", "etapa"]}):
        r = conta.post("/api/bi/consultar", corpo)
        assert r.status_code == 400, (corpo, r.text)
    assert conta.get("/api/bi/valores?fonte=oportunidades&campo=valor").status_code == 400
    # Texto estranho num filtro é só um valor que não existe.
    assert _consulta(conta, filtros=[{"campo": "origem", "valores": ["' or 1=1 --"]}])["geral"] == [0]


def test_analises_salvas_excel_e_chat(conta):
    v = _base(conta)
    outra = conta.novo_usuario("VENDEDOR", "Otto Outro")
    cfg = {"fonte": "oportunidades", "linhas": ["origem"], "colunas": ["responsavel"], "valores": [{"campo": "valor", "agg": "soma"}],
           "filtros": [], "viz": "barras"}
    assert conta.post("/api/bi/analises", {"nome": " ", "config": cfg}).status_code == 400
    assert conta.post("/api/bi/analises", {"nome": "Ruim", "config": {"fonte": "oportunidades", "linhas": ["senha_hash"]}}).status_code == 400
    a = conta.post("/api/bi/analises", {"nome": "Por origem", "config": cfg})
    assert a.status_code == 201 and a.json()["minha"] is True and a.json()["config"]["viz"] == "barras"
    id_ = a.json()["id"]
    assert [x["nome"] for x in conta.get("/api/bi/analises").json()] == ["Por origem"]
    # Enquanto não é compartilhada, só o dono vê.
    assert v.get("/api/bi/analises").json() == [] and v.get(f"/api/bi/analises/{id_}").status_code == 404
    assert v.put(f"/api/bi/analises/{id_}", {"nome": "X", "config": cfg}).status_code == 404

    assert conta.post(f"/api/bi/analises/{id_}/compartilhar", {}).status_code == 400
    assert v.post(f"/api/bi/analises/{id_}/compartilhar", {"pessoas": [outra.id]}).status_code == 404
    assert conta.post(f"/api/bi/analises/{id_}/compartilhar", {"pessoas": [v.id]}).json() == {"enviadas": 1}
    msgs = v.get(f"/api/chat/pessoa/{conta.usuario_id}").json()["mensagens"]
    assert msgs[-1]["texto"] == f"📊 Análise do BI: Por origem\n#/bi/{id_}"
    # Compartilhada: a outra pessoa abre, mas não altera nem apaga; os números são os dela.
    aberta = v.get(f"/api/bi/analises/{id_}").json()
    assert aberta["minha"] is False and aberta["compartilhada"] is True and aberta["autor"].startswith("Admin")
    assert v.put(f"/api/bi/analises/{id_}", {"nome": "X", "config": cfg}).status_code == 403
    assert v.delete(f"/api/bi/analises/{id_}").status_code == 403
    assert _consulta(v, **{k: aberta["config"][k] for k in ("linhas", "colunas", "valores")})["geral"] == [1000.0]

    assert conta.put(f"/api/bi/analises/{id_}", {"nome": "Origem x vendedor", "config": cfg}).json()["nome"] == "Origem x vendedor"

    from openpyxl import load_workbook
    for corpo, cab, total in ((cfg, ["Origem", "Admin", "Vera Vendedora", "Total"], 1450),
                              ({**cfg, "colunas": []}, ["Origem", "Soma de Valor total"], 1450)):
        r = conta.post("/api/bi/excel", {**corpo, "nome": "Origem x vendedor"})
        assert r.status_code == 200 and "Origem x vendedor.xlsx" in r.headers["content-disposition"]
        ws = load_workbook(io.BytesIO(r.content)).active
        cabecalho = [c.value for c in ws[1]]
        assert cabecalho[0] == cab[0] and cabecalho[-1] == cab[-1] and len(cabecalho) == len(cab)
        assert ws.cell(row=ws.max_row, column=1).value == "Total" and ws.cell(row=ws.max_row, column=ws.max_column).value == total
        assert {ws.cell(row=i, column=1).value for i in range(2, ws.max_row)} == {"Site", "Indicação", "(sem valor)"}

    assert conta.delete(f"/api/bi/analises/{id_}").status_code == 200
    assert conta.get("/api/bi/analises").json() == []


def test_bi_e_isolado_por_empresa_e_depende_do_plano(conta, nova_conta):
    _base(conta)
    b = nova_conta()
    assert _consulta(b)["geral"] == [0] and b.get("/api/bi/valores?fonte=oportunidades&campo=origem").json() == []
    a = conta.post("/api/bi/analises", {"nome": "Minha", "config": {"fonte": "oportunidades"}}).json()
    assert b.get(f"/api/bi/analises/{a['id']}").status_code == 404 and b.get("/api/bi/analises").json() == []

    with como_sistema() as s:
        essencial = s.execute(text("select id from planos where nome = 'Essencial'")).scalar_one()
        completo = s.execute(text("select id from planos where nome = 'Completo'")).scalar_one()
    planos.definir_conta(conta.empresa_id, essencial, None, None)
    try:
        r = conta.get("/api/bi/fontes")
        assert r.status_code == 403 and "O plano da sua empresa não inclui" in r.json()["erro"]
        # BI avulso sem Leads nem Relacionamento: essas fontes somem e a consulta nelas é recusada.
        planos.definir_conta(conta.empresa_id, essencial, ["bi"], None)
        assert [f["chave"] for f in conta.get("/api/bi/fontes").json()] == ["oportunidades", "atividades", "clientes"]
        assert conta.post("/api/bi/consultar", {"fonte": "faturamento"}).status_code == 403
    finally:
        planos.definir_conta(conta.empresa_id, completo, None, None)
