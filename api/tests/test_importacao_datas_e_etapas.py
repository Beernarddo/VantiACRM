"""Importação de dados antigos de outro CRM: data de fechamento da oportunidade, "cliente desde" da
empresa e criação das etapas do funil que faltarem (API de integração, planilha e conector)."""
import datetime as dt

import httpx

from apoio_integracoes import ComChave, importar, nova_chave, precisa_de
from vantia.modulos.conexao import servico as conexoes

OPS = "/api/integracao/v1/oportunidades"


def _op(conta, id_: int) -> dict:
    return conta.get(f"/api/oportunidades/{id_}").json()["oportunidade"]


def _org(conta, nome: str) -> dict:
    return next(o for o in conta.get("/api/organizacoes").json()["itens"] if o["nome"] == nome)


def _etapas(conta) -> list[dict]:
    return conta.get("/api/funil/etapas").json()


# ---------------------------------------------------------------- data de fechamento e cliente desde


def test_data_de_fechamento_vem_do_outro_sistema(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/organizacoes")
    com = ComChave(cliente, nova_chave(conta))
    hoje = dt.date.today()
    amanha = (hoje + dt.timedelta(days=1)).isoformat()
    r = com.post(OPS, [
        {"codigoExterno": "G-1", "empresa": "Mercado Sol", "produto": "Link", "status": "Ganha", "dataFechamento": "10/03/2024"},
        {"codigoExterno": "P-1", "empresa": "Mercado Sol", "produto": "Voz", "status": "Perdida", "motivoPerda": "Preço",
         "dataFechamento": "2025-01-15T09:30:00"},
        {"codigoExterno": "F-1", "empresa": "Do Futuro", "status": "Ganha", "dataFechamento": amanha},
        {"codigoExterno": "A-1", "empresa": "Loja Aberta", "status": "Aberta", "dataFechamento": "2024-02-02"},
        {"codigoExterno": "H-1", "empresa": "Loja de Hoje", "status": "Ganha"},
        {"codigoExterno": "X-1", "empresa": "Data Ruim", "status": "Ganha", "dataFechamento": "ontem"}]).json()
    assert (r["criados"], r["erros"]) == (4, 2), r
    assert r["itens"][2]["erro"] == f"A data de fechamento não pode ser no futuro: {amanha}"
    assert r["itens"][5]["erro"] == 'Data inválida em "dataFechamento": ontem (use dd/mm/aaaa ou aaaa-mm-dd)'
    ids = {i["codigoExterno"]: i["id"] for i in r["itens"]}

    ganha = _op(conta, ids["G-1"])
    assert ganha["status"] == "GANHA" and ganha["fechadaEm"].startswith("2024-03-10")
    perdida = _op(conta, ids["P-1"])
    assert perdida["status"] == "PERDIDA" and perdida["fechadaEm"].startswith("2025-01-15")
    assert _op(conta, ids["A-1"])["fechadaEm"] is None, "aberta não tem data de fechamento"
    assert _op(conta, ids["H-1"])["fechadaEm"].startswith(hoje.isoformat()), "sem a data, continua valendo o dia da importação"
    # A linha com erro não deixou a empresa dela para trás.
    assert sorted(o["nome"] for o in conta.get("/api/organizacoes").json()["itens"]) == ["Loja Aberta", "Loja de Hoje", "Mercado Sol"]

    # Cliente desde = a venda ganha mais antiga (a perdida não conta); sem data, o dia de hoje.
    assert _org(conta, "Mercado Sol")["clienteDesde"] == "2024-03-10"
    assert _org(conta, "Loja de Hoje")["clienteDesde"] == hoje.isoformat()
    com.post(OPS, [{"codigoExterno": "G-2", "empresa": "Mercado Sol", "status": "Ganha", "dataFechamento": "02/05/2023"},
                   {"codigoExterno": "G-3", "empresa": "Mercado Sol", "status": "Ganha", "dataFechamento": "2025-06-01"}])
    assert _org(conta, "Mercado Sol")["clienteDesde"] == "2023-05-02", "fica a menor; a venda mais nova não empurra a data"

    # Atualização de uma já fechada: mandar a data corrige (e puxa o "cliente desde" junto).
    r = com.post(OPS, [{"codigoExterno": "H-1", "dataFechamento": "01/08/2022"}]).json()
    assert r["atualizados"] == 1, r
    assert _op(conta, ids["H-1"])["fechadaEm"].startswith("2022-08-01")
    assert _org(conta, "Loja de Hoje")["clienteDesde"] == "2022-08-01"
    assert any("Data de fechamento acertada para 01/08/2022" in h["texto"]
               for h in conta.get(f"/api/oportunidades/{ids['H-1']}").json()["historico"])

    # Reenvio sem a data (com etapa, que reabre e fecha de novo): a data que já estava continua.
    r = com.post(OPS, [{"codigoExterno": "G-1", "etapa": "Proposta", "status": "Ganha"}]).json()
    assert r["atualizados"] == 1, r
    depois = _op(conta, ids["G-1"])
    assert depois["status"] == "GANHA" and depois["fechadaEm"] == ganha["fechadaEm"]
    # Trocar de ganha para perdida sem data: aí a data é a de agora.
    com.post(OPS, [{"codigoExterno": "G-3", "status": "Perdida", "motivoPerda": "Desistiu"}])
    assert _op(conta, ids["G-1"])["fechadaEm"].startswith("2024-03-10")
    g3 = conta.get("/api/oportunidades?q=G-3").json()["itens"][0]
    assert g3["status"] == "PERDIDA" and g3["fechadaEm"].startswith(hoje.isoformat())


def test_planilha_aceita_a_coluna_da_data_de_fechamento(cliente, conta):
    precisa_de(cliente, "/api/oportunidades")
    csv = "Código;Empresa;Status;Fechada em\nPL-1;Loja Azul;Ganha;05/11/2021\n"
    r = importar(conta, "/api/importacao/oportunidades", csv.encode()).json()
    assert (r["criados"], r["erros"], r["colunasIgnoradas"]) == (1, 0, []), r
    assert _op(conta, r["itens"][0]["id"])["fechadaEm"].startswith("2021-11-05")


def test_cliente_desde_pode_ser_informado_pela_gestao(cliente, conta):
    precisa_de(cliente, "/api/organizacoes")
    amanha = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    r = conta.post("/api/organizacoes", {"nome": "Cliente Antigo", "situacao": "CLIENTE", "clienteDesde": "2019-04-01"})
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["clienteDesde"] == "2019-04-01"
    url = f"/api/organizacoes/{o['id']}"

    r = conta.put(url, {"nome": "Cliente Antigo", "situacao": "CLIENTE", "clienteDesde": amanha})
    assert r.status_code == 400 and r.json() == {"erro": '"Cliente desde" não pode ser uma data no futuro.'}
    assert conta.post("/api/organizacoes", {"nome": "Outro", "clienteDesde": amanha}).status_code == 400
    # Sem o campo, a data fica como está.
    assert conta.put(url, {"nome": "Cliente Antigo", "situacao": "CLIENTE"}).json()["clienteDesde"] == "2019-04-01"

    gestor, vendedor = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR")
    assert gestor.put(url, {"nome": "Cliente Antigo", "clienteDesde": "2018-01-20"}).json()["clienteDesde"] == "2018-01-20"
    # Cliente de outro responsável: o vendedor não edita nada (R-03).
    assert vendedor.put(url, {"nome": "Cliente Antigo", "cidade": "Santos"}).status_code == 403
    # No cliente dele, o vendedor não muda a data (devolver a mesma, como a tela faz ao salvar a ficha, não é mudar).
    assert vendedor.post("/api/organizacoes", {"nome": "Do vendedor", "clienteDesde": "2010-01-01"}).status_code == 403
    dele = vendedor.post("/api/organizacoes", {"nome": "Do vendedor"})
    assert dele.status_code == 201, dele.text
    url = f"/api/organizacoes/{dele.json()['id']}"
    assert gestor.put(url, {"nome": "Do vendedor", "clienteDesde": "2018-01-20"}).json()["clienteDesde"] == "2018-01-20"
    assert vendedor.put(url, {"nome": "Do vendedor", "clienteDesde": "2010-01-01"}).status_code == 403
    r = vendedor.put(url, {"nome": "Do vendedor", "clienteDesde": "2018-01-20", "cidade": "Santos"})
    assert r.status_code == 200 and r.json()["clienteDesde"] == "2018-01-20" and r.json()["cidade"] == "Santos"
    assert conta.get(url).json()["organizacao"]["clienteDesde"] == "2018-01-20"


# ---------------------------------------------------------------- etapas que não existem no funil


def test_cria_no_fim_do_funil_a_etapa_que_faltar(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/funil/etapas")
    com = ComChave(cliente, nova_chave(conta))
    antes = [e["nome"] for e in _etapas(conta)]

    # Sem pedir, continua sendo erro na linha (e nada é criado).
    r = com.post(OPS, [{"codigoExterno": "E-1", "empresa": "Loja", "etapa": "Contrato em análise"}]).json()
    assert r["erros"] == 1 and "não existe no funil" in r["itens"][0]["erro"]
    assert [e["nome"] for e in _etapas(conta)] == antes

    r = com.post(OPS + "?criarEtapas=true", [
        {"codigoExterno": "E-1", "empresa": "Loja", "etapa": "Contrato em análise"},
        {"codigoExterno": "E-2", "empresa": "Loja", "etapa": "contrato em analise"},   # a mesma, escrita diferente
        {"codigoExterno": "E-3", "empresa": "Loja", "etapa": "proposta"},              # já existia
        {"codigoExterno": "E-4", "empresa": "Loja", "etapa": "Só desta linha", "valor": "-1"},  # linha com erro
        {"codigoExterno": "E-5", "empresa": "Loja", "etapa": "N" * 61}]).json()
    assert (r["criados"], r["erros"]) == (3, 2), r
    assert r["itens"][3]["erro"] == "O valor não pode ser negativo."
    assert "Nome de etapa muito longo" in r["itens"][4]["erro"]
    etapas = _etapas(conta)
    assert [e["nome"] for e in etapas] == antes + ["Contrato em análise"], "uma só, no fim; a da linha com erro foi desfeita"
    nova = etapas[-1]
    assert nova["probabilidade"] == 0 and nova["ordem"] > etapas[-2]["ordem"]
    assert _op(conta, r["itens"][0]["id"])["etapa"]["id"] == nova["id"]
    assert _op(conta, r["itens"][1]["id"])["etapa"]["id"] == nova["id"]
    assert _op(conta, r["itens"][2]["id"])["etapa"]["nome"] == "Proposta"


def test_criar_etapas_para_em_vinte(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/funil/etapas")
    com = ComChave(cliente, nova_chave(conta))
    ja = len(_etapas(conta))
    cabem = 20 - ja
    r = com.post(OPS + "?criarEtapas=true", [{"codigoExterno": f"L-{i}", "empresa": "Loja", "etapa": f"Fase {i}"}
                                             for i in range(cabem + 3)]).json()
    assert (r["criados"], r["erros"]) == (cabem, 3), r
    assert "o funil já tem 20 etapas (máximo 20)" in r["itens"][-1]["erro"]
    assert len(_etapas(conta)) == 20
    # Etapa que já existe continua entrando normalmente.
    r = com.post(OPS + "?criarEtapas=true", [{"codigoExterno": "L-fim", "empresa": "Loja", "etapa": "Fase 0"}]).json()
    assert r["criados"] == 1, r


def test_planilha_cria_etapas_so_para_o_administrador(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/funil/etapas")
    vendedor = conta.novo_usuario("VENDEDOR")
    csv = "Código;Empresa;Etapa\nPE-1;Loja Azul;Homologação\n".encode()
    r = importar(conta, "/api/importacao/oportunidades", csv).json()
    assert r["erros"] == 1 and "não existe no funil" in r["itens"][0]["erro"]
    r = importar(vendedor, "/api/importacao/oportunidades?criarEtapas=true", csv).json()
    assert r["itens"][0]["erro"] == 'Etapa "Homologação" não existe no funil e só o administrador pode criar etapas.'
    assert "Homologação" not in [e["nome"] for e in _etapas(conta)]
    r = importar(conta, "/api/importacao/oportunidades?criarEtapas=true", csv).json()
    assert (r["criados"], r["erros"]) == (1, 0), r
    assert _etapas(conta)[-1]["nome"] == "Homologação"


# ---------------------------------------------------------------- conector ("Conectar o seu sistema")


def test_conector_traz_data_de_fechamento_e_cria_etapas(cliente, conta, monkeypatch):
    precisa_de(cliente, "/api/oportunidades", "/api/conexoes", "/api/funil/etapas")
    negocios = [{"codigo": "N-1", "nome": "Link 500MB", "cliente": "Padaria Central", "fase": "Contrato assinado",
                 "situacao": "Ganha", "fechadoEm": "2023-09-12T14:22:10"}]

    def outro_sistema(metodo, url, *, cabecalhos=None, corpo=None):
        return httpx.Response(200, json=negocios, request=httpx.Request(metodo, url))

    monkeypatch.setattr(conexoes, "_pedir", outro_sistema)
    campos = conta.get("/api/conexoes/campos").json()
    assert "dataFechamento" in {x["campo"] for x in campos["OPORTUNIDADES"]["campos"]}
    assert "dataFechamento" not in {x["campo"] for x in campos["LEADS"]["campos"]}

    c = conta.post("/api/conexoes", {"nome": "Nexo", "urlBase": "https://nexo.cliente.com.br"}).json()
    busca = {"destino": "OPORTUNIDADES", "caminho": "/v2/negocios",
             "mapa": {"codigoExterno": "codigo", "titulo": "nome", "empresa": "cliente", "etapa": "fase",
                      "status": "situacao", "dataFechamento": "fechadoEm"}}
    r = conta.post(f"/api/conexoes/{c['id']}/buscas", busca)
    assert r.status_code == 201, r.text
    b = r.json()
    assert b["criarEtapas"] is False and b["mapa"]["dataFechamento"] == "fechadoEm"

    # Desligada: a etapa que não existe é erro na linha.
    j = conta.post(f"/api/conexoes/buscas/{b['id']}/rodar").json()
    assert (j["ok"], j["criados"], j["erros"]) == (True, 0, 1), j
    assert "não existe no funil" in j["primeirosErros"][0]["erro"]

    b = conta.put(f"/api/conexoes/buscas/{b['id']}", {**busca, "criarEtapas": True}).json()
    assert b["criarEtapas"] is True
    assert conta.get("/api/conexoes").json()[0]["buscas"][0]["criarEtapas"] is True
    j = conta.post(f"/api/conexoes/buscas/{b['id']}/rodar").json()
    assert (j["ok"], j["criados"], j["erros"]) == (True, 1, 0), j
    assert _etapas(conta)[-1]["nome"] == "Contrato assinado"
    op = conta.get("/api/oportunidades?q=N-1").json()["itens"][0]
    assert op["status"] == "GANHA" and op["etapa"]["nome"] == "Contrato assinado" and op["fechadaEm"].startswith("2023-09-12")
    assert _org(conta, "Padaria Central")["clienteDesde"] == "2023-09-12"

    # Rodar de novo (como a busca de hora em hora) não mexe na data nem duplica a etapa.
    n = len(_etapas(conta))
    j = conta.post(f"/api/conexoes/buscas/{b['id']}/rodar").json()
    assert (j["atualizados"], j["erros"]) == (1, 0), j
    assert len(_etapas(conta)) == n
    assert conta.get("/api/oportunidades?q=N-1").json()["itens"][0]["fechadaEm"] == op["fechadaEm"]

    # Em busca de leads a opção não vale (lead não tem etapa).
    r = conta.post(f"/api/conexoes/{c['id']}/buscas", {"destino": "LEADS", "caminho": "/v2/leads", "criarEtapas": True,
                                                       "mapa": {"razaoSocial": "cliente"}})
    assert r.status_code == 201 and r.json()["criarEtapas"] is False
