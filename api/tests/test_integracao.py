"""Porta de entrada para outros CRMs: chave de API, API de integração e importação de planilha.
(Porte do IntegracaoTest, mais os conversores de texto e o leitor de CSV.)"""
import datetime as dt
from decimal import Decimal

import pytest

from apoio_integracoes import ComChave, eventos, importar, nova_chave, precisa_de
from vantia.modulos.integracao import leitor_csv, texto
from vantia.nucleo import seguranca
from vantia.nucleo.erros import NegocioException

# ---------------------------------------------------------------- conversores


def test_texto_chave_numero_e_data():
    assert texto.chave("Razão Social") == "razaosocial"
    assert texto.chave(" E-mail do Responsável ") == "emaildoresponsavel"
    assert texto.chave(None) == ""
    assert texto.numero("R$ 1.200,50", "v") == Decimal("1200.50")
    assert texto.numero("1200.50", "v") == Decimal("1200.50")
    assert texto.numero("1,200.50", "v") == Decimal("1200.50")
    assert texto.numero("1.200", "v") == Decimal("1200")
    assert texto.numero("12,5", "v") == Decimal("12.5")
    assert texto.numero("  ", "v") is None and texto.numero("abc", "v") is None
    with pytest.raises(NegocioException) as e:
        texto.numero("1-2", "valor")
    assert e.value.mensagem == 'Valor inválido em "valor": 1-2'
    assert texto.data("31/12/2026", "d") == dt.date(2026, 12, 31)
    assert texto.data("1/2/2026", "d") == dt.date(2026, 2, 1)
    assert texto.data("05/03/26", "d") == dt.date(2026, 3, 5)
    assert texto.data("05-03-2026", "d") == dt.date(2026, 3, 5)
    assert texto.data("05.03.2026", "d") == dt.date(2026, 3, 5)
    assert texto.data("2026-12-01T10:00:00", "d") == dt.date(2026, 12, 1)
    assert texto.data("", "d") is None
    with pytest.raises(NegocioException) as e:
        texto.data("amanhã", "previsaoFechamento")
    assert e.value.mensagem == 'Data inválida em "previsaoFechamento": amanhã (use dd/mm/aaaa ou aaaa-mm-dd)'


def test_leitor_csv_do_excel_brasileiro():
    csv = 'Nome;Obs\r\n"Padaria ""Pão""";"linha 1\nlinha 2"\r\n;\r\nAçaí;x\r\n'
    esperado = [["Nome", "Obs"], ['Padaria "Pão"', "linha 1\nlinha 2"], ["Açaí", "x"]]
    assert leitor_csv.ler(csv.encode("cp1252")) == esperado
    assert leitor_csv.ler(("\ufeff" + csv).encode("utf-8")) == esperado
    assert leitor_csv.ler(b'a,b\n"1,5",2') == [["a", "b"], ["1,5", "2"]]
    assert leitor_csv.ler(b"a\tb\n1\t2\n") == [["a", "b"], ["1", "2"]]
    assert leitor_csv.ler(b"") == []


# ---------------------------------------------------------------- chaves


def test_chave_so_abre_a_integracao_e_so_o_admin_cria(cliente, nova_conta):
    a = nova_conta("Empresa A")
    gestor = a.novo_usuario("GESTOR")
    assert gestor.post("/api/chaves", {"nome": "x"}).status_code == 403
    assert a.get("/api/chaves").status_code == 200  # o administrador do cliente gerencia as próprias chaves
    sup = a.suporte()
    # Criar e revogar chave é do administrador do cliente: a sessão de suporte só lista (auditoria R-19).
    assert sup.post("/api/chaves", {"nome": "do suporte"}).status_code == 403
    assert a.post("/api/chaves", {}).json() == {"erro": "Dê um nome para a chave."}
    assert a.post("/api/chaves", {"nome": "n" * 81}).json() == {"erro": "Nome muito longo."}

    r = a.post("/api/chaves", {"nome": " Meu outro CRM "})
    assert r.status_code == 201
    chave = r.json()["segredo"]
    assert chave.startswith("vtk_") and len(chave) == 52
    dto = r.json()["chave"]
    assert dto["nome"] == "Meu outro CRM" and dto["prefixo"] == chave[:12] and dto["revogada"] is False
    assert dto["criadoPor"]["id"] == a.usuario_id and dto["ultimoUso"] is None
    assert chave not in sup.get("/api/chaves").text
    # No banco fica só o hash (mesmo formato do sistema anterior: sha256 em hexadecimal).
    from apoio_integracoes import contar
    assert contar("select count(*) from chaves_api where hash = :h", h=seguranca.sha256_hex(chave)) == 1

    com = ComChave(cliente, chave)
    ping = com.get("/api/integracao/v1/ping")
    assert ping.status_code == 200
    assert ping.json() == {"ok": True, "empresa": "Empresa A", "chave": "Integração Meu outro CRM"}
    assert com.get("/api/eu").status_code == 401, "chave não abre a API das telas"
    assert a.get("/api/integracao/v1/ping").status_code == 401, "login não abre a integração"
    assert ComChave(cliente, "vtk_inventada").get("/api/integracao/v1/ping").status_code == 401
    assert cliente.get("/api/integracao/v1/ping").status_code == 401
    assert cliente.get("/api/integracao/v1/ping", headers={"Authorization": f"Bearer {chave}"}).status_code == 200
    assert sup.get("/api/chaves").json()[0]["ultimoUso"] is not None

    id_ = sup.get("/api/chaves").json()[0]["id"]
    assert sup.delete(f"/api/chaves/{id_}").status_code == 403
    assert a.delete(f"/api/chaves/{id_}").status_code == 204
    assert com.get("/api/integracao/v1/ping").status_code == 401, "revogada"
    assert sup.get("/api/chaves").json()[0]["revogada"] is True


def test_chave_para_de_funcionar_se_o_dono_deixa_de_ser_admin(cliente, conta):
    outro_admin = conta.novo_usuario("ADMIN")
    com = ComChave(cliente, nova_chave(conta))
    assert com.get("/api/integracao/v1/ping").status_code == 200
    assert outro_admin.put(f"/api/usuarios/{conta.usuario_id}", {"papel": "VENDEDOR"}).status_code == 200
    assert com.get("/api/integracao/v1/ping").status_code == 401


def test_chaves_sao_de_cada_empresa_e_tem_limite(nova_conta):
    a, b = nova_conta(), nova_conta()
    sa, sb = a, b  # criar e revogar chave é do administrador (a sessão de suporte só lista)
    nova_chave(a)
    id_a = sa.get("/api/chaves").json()[0]["id"]
    assert sb.get("/api/chaves").json() == []
    r = sb.delete(f"/api/chaves/{id_a}")
    assert r.status_code == 404 and r.json() == {"erro": "Chave não encontrada."}
    assert sa.get("/api/chaves").json()[0]["revogada"] is False
    for i in range(9):
        nova_chave(a, f"chave {i}")
    r = sa.post("/api/chaves", {"nome": "a décima primeira"})
    assert r.status_code == 409 and r.json() == {"erro": "Limite de 10 chaves ativas. Revogue uma antes."}
    # Revogada não conta no limite e vai para o fim da lista.
    assert sa.delete(f"/api/chaves/{id_a}").status_code == 204
    assert sa.post("/api/chaves", {"nome": "agora cabe"}).status_code == 201
    assert sa.get("/api/chaves").json()[-1]["id"] == id_a


# ---------------------------------------------------------------- API de integração


def test_api_valida_o_lote(cliente, conta):
    com = ComChave(cliente, nova_chave(conta))
    assert com.post("/api/integracao/v1/leads", []).json() == {"erro": "Nenhum registro recebido."}
    r = com.post("/api/integracao/v1/oportunidades", [{}] * 501)
    assert r.status_code == 400 and r.json() == {"erro": "Máximo de 500 registros por chamada. Divida em lotes."}
    assert com.post("/api/integracao/v1/leads", {"razaoSocial": "não é lista"}).status_code == 400
    r = com.post("/api/integracao/v1/leads", [None])
    assert r.status_code == 200 and r.json()["itens"][0] == {"linha": 1, "codigoExterno": None, "id": None, "acao": "ERRO",
                                                            "erro": "Item vazio."}


def test_api_cria_e_atualiza_leads_pelo_codigo_sem_duplicar(cliente, conta):
    precisa_de(cliente, "/api/leads")
    vendedor = conta.novo_usuario("VENDEDOR")
    com = ComChave(cliente, nova_chave(conta))

    r = com.post("/api/integracao/v1/leads", [
        {"codigoExterno": "X-1", "razaoSocial": "Alfa", "interesse": "Fibra", "status": "Em contato", "responsavel": vendedor.email},
        {"codigoExterno": "X-2", "razaoSocial": "Beta"},
        {"codigoExterno": "X-3", "interesse": "sem razão social"},
        {"codigoExterno": "X-4", "razaoSocial": "Gama", "status": "Convertido"},
        {"codigoExterno": "X-5", "razaoSocial": "Delta", "responsavel": "ninguem@nada.com"}]).json()
    assert (r["recebidos"], r["criados"], r["atualizados"], r["erros"]) == (5, 2, 0, 3)
    assert r["itens"][0]["acao"] == "CRIADO" and r["itens"][0]["linha"] == 1 and r["itens"][0]["codigoExterno"] == "X-1"
    assert r["itens"][2]["erro"] == "Informe a razão social." and r["itens"][2]["id"] is None
    assert r["itens"][3]["erro"] == 'Status "Convertido" não se importa: use "Gerar oportunidade" no CRM.'
    assert r["itens"][4]["erro"] == "Responsável não encontrado: ninguem@nada.com"
    assert r["colunasIgnoradas"] == []

    r2 = com.post("/api/integracao/v1/leads", [{"codigoExterno": "X-1", "status": "qualificado"}]).json()
    assert r2["atualizados"] == 1 and r2["itens"][0]["id"] == r["itens"][0]["id"]

    lista = conta.get("/api/leads?q=alfa").json()
    assert lista["total"] == 1
    alfa = lista["itens"][0]
    assert alfa["status"] == "QUALIFICADO"
    assert alfa["interesse"] == "Fibra", "campo que não veio fica como estava"
    assert alfa["responsavel"]["id"] == vendedor.id
    assert vendedor.get("/api/leads").json()["total"] == 1, "vendedor vê o lead que veio para ele"

    # Os mesmos eventos de quem cadastra pela tela.
    assert [e["codigoExterno"] for e in eventos(conta.empresa_id, "lead.criado")] == ["X-1", "X-2"]
    assert [e["status"] for e in eventos(conta.empresa_id, "lead.atualizado")] == ["QUALIFICADO"]


def test_chave_de_uma_empresa_so_grava_nela(cliente, nova_conta):
    precisa_de(cliente, "/api/leads")
    a, b = nova_conta("A"), nova_conta("B")
    ComChave(cliente, nova_chave(a)).post("/api/integracao/v1/leads", [{"codigoExterno": "C-1", "razaoSocial": "Só da A"}])
    assert b.get("/api/leads").json()["total"] == 0
    assert a.get("/api/leads").json()["total"] == 1
    # Mesmo código vindo da chave de B cria outro registro, na B.
    r = ComChave(cliente, nova_chave(b)).post("/api/integracao/v1/leads", [{"codigoExterno": "C-1", "razaoSocial": "Da B"}]).json()
    assert r["criados"] == 1
    assert a.get("/api/leads").json()["itens"][0]["razaoSocial"] == "Só da A"


def test_api_de_oportunidades_acha_empresa_etapa_e_status(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/organizacoes")
    com = ComChave(cliente, nova_chave(conta))
    r = com.post("/api/integracao/v1/oportunidades", [
        {"codigoExterno": "OP-1", "empresa": "Mercado Sol", "cnpj": "11.222.333/0001-44", "produto": "Link", "etapa": "proposta",
         "contato": "Joana Lima", "mensalidade": "1.200,00", "valor": "14400", "previsaoFechamento": "31/12/2026"},
        {"codigoExterno": "OP-2", "cnpj": "11222333000144", "produto": "Voz", "status": "Ganha", "valor": 300},
        {"codigoExterno": "OP-3", "empresa": "X", "etapa": "Etapa que não existe"},
        {"codigoExterno": "OP-4", "empresa": "Mercado Sol", "valor": "-5"},
        {"codigoExterno": "OP-5"}]).json()
    assert r["criados"] == 2 and r["erros"] == 3
    assert "não existe no funil" in r["itens"][2]["erro"]
    assert r["itens"][3]["erro"] == "O valor não pode ser negativo."
    assert r["itens"][4]["erro"] == "Informe o título, a empresa ou o produto."
    # Só "Mercado Sol": a OP-2 achou a mesma pelo CNPJ, e a empresa "X" da linha com erro foi desfeita junto.
    assert conta.get("/api/organizacoes").json()["total"] == 1, "empresa pelo CNPJ, sem duplicar"
    assert [e["nome"] for e in eventos(conta.empresa_id, "organizacao.criada")] == ["Mercado Sol"]
    assert [e["nome"] for e in eventos(conta.empresa_id, "contato.criado")] == ["Joana Lima"]
    assert len(eventos(conta.empresa_id, "oportunidade.criada")) == 2
    assert len(eventos(conta.empresa_id, "oportunidade.ganha")) == 1

    op1 = r["itens"][0]["id"]
    o1 = conta.get(f"/api/oportunidades/{op1}").json()["oportunidade"]
    assert o1["titulo"] == "Link - Mercado Sol"
    assert o1["etapa"]["nome"] == "Proposta"
    assert o1["mensalidade"] == 1200
    assert o1["previsaoFechamento"] == "2026-12-31"
    assert o1["contato"]["nome"] == "Joana Lima"
    op2 = r["itens"][1]["id"]
    assert conta.get(f"/api/oportunidades/{op2}").json()["oportunidade"]["status"] == "GANHA"

    r2 = com.post("/api/integracao/v1/oportunidades", [
        {"codigoExterno": "OP-1", "valor": "20.000,00", "status": "perdida", "motivoPerda": "Preço", "empresa": "MERCADO SOL",
         "contato": "joana lima"}]).json()
    assert r2["atualizados"] == 1
    o1b = conta.get(f"/api/oportunidades/{op1}").json()["oportunidade"]
    assert o1b["valor"] == 20000
    assert o1b["status"] == "PERDIDA"
    assert o1b["motivoPerda"] == "Preço"
    assert o1b["produto"] == "Link"
    assert o1b["contato"]["id"] == o1["contato"]["id"], "contato da mesma empresa pelo nome, sem duplicar"
    assert o1b["previsaoFechamento"] == "2026-12-31" and o1b["mensalidade"] == 1200

    # Voltar a aberta pela integração reabre.
    com.post("/api/integracao/v1/oportunidades", [{"codigoExterno": "OP-1", "status": "aberta"}])
    assert conta.get(f"/api/oportunidades/{op1}").json()["oportunidade"]["status"] == "ABERTA"
    r3 = com.post("/api/integracao/v1/oportunidades", [{"codigoExterno": "OP-1", "status": "talvez"}]).json()
    assert r3["itens"][0]["erro"] == "Status de oportunidade desconhecido: talvez (use Aberta, Ganha ou Perdida)"


# ---------------------------------------------------------------- importação de planilha


def test_importacao_recusa_arquivo_que_nao_serve(conta):
    assert conta.post("/api/importacao/leads").json() == {"erro": "Escolha a planilha (.xlsx ou .csv)."}
    r = importar(conta, "/api/importacao/leads", bytes([1, 2]), "planilha.xlsx")
    assert r.status_code == 400 and "Não consegui abrir essa planilha" in r.json()["erro"]
    r = importar(conta, "/api/importacao/leads", bytes([1, 2]), "planilha.xls")
    assert r.status_code == 400 and "formato antigo do Excel" in r.json()["erro"]
    r = importar(conta, "/api/importacao/leads", b"Razao social\n")
    assert r.json() == {"erro": "A planilha precisa de uma linha de títulos e pelo menos uma linha de dados."}
    r = importar(conta, "/api/importacao/oportunidades", b"Abc;Def\n1;2\n")
    assert r.json() == {"erro": "Nenhuma coluna reconhecida. Baixe a planilha modelo e use os mesmos títulos."}
    r = importar(conta, "/api/importacao/leads", b"x" * (5 * 1024 * 1024 + 1))
    assert r.status_code == 400 and r.json() == {"erro": "Arquivo maior que 5 MB. Divida em partes."}

    m = conta.get("/api/importacao/modelo/leads")
    assert m.status_code == 200 and m.content.startswith(b"\xef\xbb\xbfC\xc3\xb3digo externo;Raz\xc3\xa3o social;")
    assert m.headers["content-disposition"] == 'attachment; filename="modelo-leads.csv"'
    assert m.headers["content-type"].lower().replace(" ", "") == "text/csv;charset=utf-8"
    m = conta.get("/api/importacao/modelo/oportunidades")
    assert m.headers["content-disposition"] == 'attachment; filename="modelo-oportunidades.csv"'
    assert "Valor total" in m.content.decode("utf-8")


def test_importa_planilha_do_excel_brasileiro(cliente, conta):
    precisa_de(cliente, "/api/leads", "/api/oportunidades")
    csv = ("Razão Social;CNPJ;Interesse;Situação;Telefone;Coluna estranha\r\n"
           "Açougue São João;12.345.678/0001-90;Fibra;Novo;(11) 3333-4444;x\r\n"
           ";;;;;sem razão\r\n"
           "\"Padaria \"\"Pão Quente\"\"\";;Voz;Em contato;;\r\n")
    # Excel salva "CSV" em Windows-1252: acentos precisam chegar certos.
    r = importar(conta, "/api/importacao/leads", csv.encode("cp1252"), "leads.csv").json()
    assert r["criados"] == 2 and r["erros"] == 1
    assert r["itens"][1]["linha"] == 3, "número da linha na planilha"
    assert r["colunasIgnoradas"] == ["Coluna estranha"]
    lista = conta.get("/api/leads", params={"q": "joão"}).json()
    assert lista["itens"][0]["razaoSocial"] == "Açougue São João"
    assert lista["itens"][0]["cnpj"] == "12345678000190" and lista["itens"][0]["telefone"] == "(11) 3333-4444"
    assert conta.get("/api/leads?q=quente").json()["itens"][0]["razaoSocial"] == 'Padaria "Pão Quente"'

    ops = "\ufeffCódigo externo,Empresa,Produto,Etapa,Valor total\nP-1,Loja Azul,Plano Pro,Negociação,\"1.500,00\"\n"
    ro = importar(conta, "/api/importacao/oportunidades", ops.encode("utf-8"), "ops.csv").json()
    assert ro["criados"] == 1
    op = conta.get("/api/oportunidades?q=P-1").json()["itens"][0]
    assert op["valor"] == 1500
    assert op["etapa"]["nome"] == "Negociação"

    # O modelo que a tela oferece entra sem erro.
    for tipo in ("leads", "oportunidades"):
        m = importar(conta, f"/api/importacao/{tipo}", conta.get(f"/api/importacao/modelo/{tipo}").content).json()
        assert (m["criados"], m["erros"], m["colunasIgnoradas"]) == (1, 0, []), m


def test_vendedor_importa_so_para_si_e_nao_sobrescreve_outros(cliente, conta):
    precisa_de(cliente, "/api/leads")
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    importar(v2, "/api/importacao/leads", "Código;Razão social\nV2-1;Do vendedor 2\n".encode())
    csv1 = "Código;Razão social;Responsável\nV2-1;Tentando sobrescrever;\nV1-1;Do vendedor 1;" + v2.email + "\n"
    r = importar(v1, "/api/importacao/leads", csv1.encode()).json()
    assert r["erros"] == 1 and r["criados"] == 1
    assert r["itens"][0]["erro"] == "Lead não encontrado."
    assert v2.get("/api/leads").json()["itens"][0]["razaoSocial"] == "Do vendedor 2"
    # Vendedor é sempre o responsável pelo que importa, mesmo pedindo outro.
    assert [x["razaoSocial"] for x in v1.get("/api/leads").json()["itens"]] == ["Do vendedor 1"]
    assert v2.get("/api/leads").json()["total"] == 1


def test_modelo_em_excel_vem_pronto_e_volta_sem_converter(conta):
    """O modelo .xlsx traz instruções, listas da empresa e exemplos que a importação pula; preenchido, entra direto."""
    import io

    from openpyxl import load_workbook

    for tipo, aba in (("leads", "Leads"), ("oportunidades", "Oportunidades")):
        m = conta.get(f"/api/importacao/modelo/{tipo}?formato=xlsx")
        assert m.status_code == 200 and m.headers["content-disposition"] == f'attachment; filename="modelo-{tipo}.xlsx"'
        wb = load_workbook(io.BytesIO(m.content))
        assert wb.sheetnames[0] == aba and "Como preencher" in wb.sheetnames
        ws = wb[aba]
        assert ws["A1"].value == "Código externo" and ws["A2"].value == "EXEMPLO-1" and ws.freeze_panes == "A2"
        assert ws["B1"].comment is not None and len(ws.data_validations.dataValidation) >= 2  # listas de escolha
        # Enviado como veio (só exemplos): não cria nada e explica.
        r = importar(conta, f"/api/importacao/{tipo}", m.content, f"modelo-{tipo}.xlsx")
        assert r.status_code == 400 and "só tem as linhas de exemplo" in r.json()["erro"]

    # A lista de responsáveis é a da própria empresa.
    wb = load_workbook(io.BytesIO(conta.get("/api/importacao/modelo/leads?formato=xlsx").content))
    assert conta.email in [c.value for c in wb["Listas"]["B"]] + [c.value for c in wb["Listas"]["A"]]

    # Preenchendo abaixo dos exemplos (CNPJ e telefone como o Excel guarda: número), entra certo e sem duplicar.
    ws = wb["Leads"]
    ws.append(["LD-9", "Padaria Central LTDA", 12345678000190, "Joana Lima", 11999990000, "joana@padaria.com", "Link dedicado", "Novo",
               "Black Friday", "Site", "Pediu contato à tarde", None])
    ws.append([None, "Oficina do Zé", None, None, None, None, None, None, None, None, None, None])
    saida = io.BytesIO()
    wb.save(saida)
    r = importar(conta, "/api/importacao/leads", saida.getvalue(), "meus-leads.xlsx").json()
    assert (r["criados"], r["atualizados"], r["erros"]) == (2, 0, 0), r
    leads = {l["razaoSocial"]: l for l in conta.get("/api/leads").json()["itens"]}
    assert set(leads) == {"Padaria Central LTDA", "Oficina do Zé"}
    padaria = leads["Padaria Central LTDA"]
    assert (padaria["cnpj"], padaria["telefone"], padaria["codigoExterno"], padaria["campanha"]) == ("12345678000190", "11999990000", "LD-9", "Black Friday")
    r = importar(conta, "/api/importacao/leads", saida.getvalue(), "meus-leads.xlsx").json()
    assert (r["criados"], r["atualizados"]) == (1, 1)  # o que tem código atualiza; o sem código entra de novo
