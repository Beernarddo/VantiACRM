"""Contratos do cliente: o que cada organização tem contratado (bloco da ficha, totais, vencimento,
entrada por integração e isolamento entre empresas)."""
import datetime as dt

from sqlalchemy import text

from apoio_clientes import criado, eventos
from apoio_integracoes import ComChave, contar, nova_chave
from vantia.modelos import Contrato
from vantia.modulos.contrato.servico import somar_meses, vencimento
from vantia.nucleo.db import transacao

HOJE = dt.date.today()
SEM_ACESSO = {"erro": "Só o responsável pelo cliente ou o gestor dele mexe nos contratos."}
NAO_ACHOU = {"erro": "Contrato não encontrado."}


def _cliente(conta, nome: str, responsavel_id: int | None = None, **mais) -> int:
    return criado(conta.post("/api/organizacoes", {"nome": nome, "responsavelId": responsavel_id, **mais}))


def _contratos(quem, cliente_id: int) -> dict:
    r = quem.get(f"/api/organizacoes/{cliente_id}/contratos")
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- CRUD e permissões


def test_crud_com_permissoes(conta):
    dono, outro, gestor = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    cli = _cliente(conta, "Mercado Sol LTDA", dono.id)
    url = f"/api/organizacoes/{cli}/contratos"
    assert _contratos(dono, cli) == {"podeVer": True, "podeEditar": True, "itens": [], "totais": {
        "total": 0, "ativos": 0, "valorMensalAtivo": 0, "proximoVencimento": None, "vencidos": 0, "emAlerta": 0}}

    # Validações.
    for corpo, msg in [({}, "Informe o produto contratado."), ({"produto": "x" * 161}, "Nome do produto muito longo."),
                       ({"produto": "Link", "valorMensal": -1}, "Valor mensal inválido."),
                       ({"produto": "Link", "quantidade": 0}, "Quantidade inválida."),
                       ({"produto": "Link", "prazoMeses": 0}, "Prazo inválido (em meses, de 1 a 600)."),
                       ({"produto": "Link", "status": "SUSPENSO"}, "Status inválido (use ATIVO, ENCERRADO ou CANCELADO)."),
                       ({"produto": "Link", "dataInicio": "ontem"}, "Dados inválidos.")]:
        r = dono.post(url, corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    assert conta.post("/api/organizacoes/999999/contratos", {"produto": "Link"}).json() == {"erro": "Cliente não encontrado."}
    assert conta.get("/api/organizacoes/999999/contratos").status_code == 404

    # O responsável pelo cliente cadastra; o cliente vira ativo, "desde" o início do contrato.
    inicio = HOJE - dt.timedelta(days=100)
    r = dono.post(url, {"numero": " 2026/001 ", "produto": " Link 500MB ", "valorMensal": 1200.5, "valorInstalacao": 300,
                        "quantidade": 2, "dataInicio": inicio.isoformat(), "prazoMeses": 24, "renovacaoAutomatica": True,
                        "observacoes": "Fidelidade de 24 meses"})
    c = r.json()
    assert r.status_code == 201, r.text
    assert (c["numero"], c["produto"], c["valorMensal"], c["valorInstalacao"], c["quantidade"]) == ("2026/001", "Link 500MB", 1200.5, 300, 2)
    assert c["status"] == "ATIVO" and c["dataFim"] is None and c["organizacaoId"] == cli and c["produtoId"] is None
    assert c["vencimento"] == somar_meses(inicio, 24).isoformat() and c["vencido"] is False and c["alerta"] is False
    org = conta.get(f"/api/organizacoes/{cli}").json()["organizacao"]
    assert org["situacao"] == "CLIENTE" and org["clienteDesde"] == inicio.isoformat()

    # Vendedor de outro cliente não vê nem mexe (a ficha ele abre: é base comum).
    assert _contratos(outro, cli) == {"podeVer": False, "podeEditar": False, "itens": [], "totais": None}
    r = outro.post(url, {"produto": "Invasão"})
    assert r.status_code == 403 and r.json() == SEM_ACESSO
    for r in (outro.put(f"/api/contratos/{c['id']}", {"produto": "Invadido"}), outro.post(f"/api/contratos/{c['id']}/encerrar"),
              outro.delete(f"/api/contratos/{c['id']}")):
        assert r.status_code == 404 and r.json() == NAO_ACHOU
    assert _contratos(dono, cli)["itens"][0]["produto"] == "Link 500MB"
    # Na Carteira, o mesmo sigilo.
    def na_carteira(quem):
        return next(i for i in quem.get("/api/organizacoes?q=Mercado Sol").json()["itens"] if i["id"] == cli)
    assert (na_carteira(dono)["contratosAtivos"], na_carteira(dono)["valorMensalContratos"]) == (1, 1200.5)
    assert (na_carteira(outro)["contratosAtivos"], na_carteira(outro)["valorMensalContratos"]) == (None, None)
    assert na_carteira(gestor)["contratosAtivos"] == 1

    # Gestão edita (campo que não vai no PUT fica vazio, como nos outros cadastros).
    r = gestor.put(f"/api/contratos/{c['id']}", {"produto": "Link 1GB", "valorMensal": 1500, "dataInicio": inicio.isoformat(),
                                                  "prazoMeses": 12})
    assert r.status_code == 200 and r.json()["produto"] == "Link 1GB" and r.json()["numero"] is None
    assert r.json()["renovacaoAutomatica"] is False and r.json()["vencimento"] == somar_meses(inicio, 12).isoformat()
    assert conta.put("/api/contratos/999999", {"produto": "x"}).json() == NAO_ACHOU

    # Encerrar / cancelar / reativar.
    r = dono.post(f"/api/contratos/{c['id']}/encerrar")
    assert r.status_code == 200 and (r.json()["status"], r.json()["dataFim"], r.json()["vencimento"]) == ("ENCERRADO", HOJE.isoformat(), None)
    assert dono.post(f"/api/contratos/{c['id']}/encerrar").json() == {"erro": "Este contrato já está encerrado."}
    r = dono.post(f"/api/contratos/{c['id']}/encerrar", {"status": "CANCELADO", "dataFim": "2026-01-31"})
    assert (r.json()["status"], r.json()["dataFim"]) == ("CANCELADO", "2026-01-31")
    assert dono.post(f"/api/contratos/{c['id']}/encerrar", {"status": "ATIVO"}).status_code == 400
    r = dono.put(f"/api/contratos/{c['id']}", {"produto": "Link 1GB", "status": "ATIVO"})
    assert (r.json()["status"], r.json()["dataFim"]) == ("ATIVO", None)

    # Eventos, com o responsável pelo CLIENTE como dono.
    evs = eventos(conta, "contrato.")
    assert [e[0] for e in evs] == ["contrato.criado", "contrato.atualizado", "contrato.encerrado", "contrato.encerrado",
                                   "contrato.atualizado"]
    assert all(e[2] == dono.id for e in evs)
    assert evs[0][1]["id"] == c["id"] and evs[0][1]["organizacaoId"] == cli and evs[0][1]["responsavelId"] == dono.id
    assert evs[2][1]["status"] == "ENCERRADO"

    # Excluir.
    assert dono.delete(f"/api/contratos/{c['id']}").status_code == 204
    assert _contratos(dono, cli)["itens"] == []
    assert dono.delete(f"/api/contratos/{c['id']}").status_code == 404
    assert eventos(conta, "contrato.")[-1][1]["excluido"] is True

    # Cliente ainda sem responsável: qualquer um da equipe cuida (a regra do pós-venda).
    with transacao(conta.empresa_id) as s:
        s.execute(text("update organizacoes set responsavel_id = null where id = :i"), {"i": cli})
    assert outro.post(url, {"produto": "Telefonia"}).status_code == 201
    assert _contratos(outro, cli)["podeVer"] is True


def test_juntar_duplicado_leva_os_contratos(conta):
    principal, duplicado = _cliente(conta, "Padaria Central LTDA"), _cliente(conta, "Padaria Central")
    c = criado(conta.post(f"/api/organizacoes/{duplicado}/contratos", {"produto": "Link", "valorMensal": 100,
                                                                       "dataInicio": "2020-05-01"}))
    assert conta.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": duplicado}).status_code == 200
    ficha = _contratos(conta, principal)
    assert [i["id"] for i in ficha["itens"]] == [c] and ficha["totais"]["ativos"] == 1
    assert conta.get(f"/api/organizacoes/{principal}").json()["organizacao"]["clienteDesde"] == "2020-05-01"


# ---------------------------------------------------------------- totais e vencimento


def test_soma_de_meses_e_vencimento():
    assert somar_meses(dt.date(2024, 1, 31), 1) == dt.date(2024, 2, 29)
    assert somar_meses(dt.date(2025, 11, 30), 3) == dt.date(2026, 2, 28)
    assert somar_meses(dt.date(2025, 12, 15), 12) == dt.date(2026, 12, 15)
    dia = dt.date(2026, 12, 7)

    def vence(inicio, prazo, renova=False, status="ATIVO"):
        return vencimento(Contrato(produto="x", data_inicio=inicio, prazo_meses=prazo, renovacao_automatica=renova,
                                   status=status), dia)

    assert vence(dt.date(2024, 3, 10), 12) == dt.date(2025, 3, 10)  # sem renovação: venceu e ficou vencido
    assert vence(dt.date(2024, 3, 10), 12, True) == dt.date(2027, 3, 10)  # renova sozinho: fim do ciclo em curso
    assert vence(dt.date(2016, 1, 15), 1, True) == dt.date(2026, 12, 15)
    assert vence(dt.date(2016, 1, 7), 1, True) == dia  # renova hoje
    assert vence(dt.date(2026, 11, 1), 36, True) == dt.date(2029, 11, 1)  # ainda no primeiro ciclo
    assert vence(dt.date(2027, 2, 1), 12, True) == dt.date(2028, 2, 1)  # começa no futuro
    assert vence(None, 12) is None and vence(dt.date(2024, 3, 10), None) is None
    assert vence(dt.date(2024, 3, 10), 12, status="ENCERRADO") is None


def test_totais_e_alerta_de_vencimento(conta):
    cli = _cliente(conta, "Cliente dos totais")
    url = f"/api/organizacoes/{cli}/contratos"
    antigo = HOJE - dt.timedelta(days=400)
    vencido = criado(conta.post(url, {"produto": "A vencido", "valorMensal": 100, "dataInicio": antigo.isoformat(), "prazoMeses": 12}))
    renova = criado(conta.post(url, {"produto": "B renova", "valorMensal": 200.5, "dataInicio": antigo.isoformat(), "prazoMeses": 12,
                                     "renovacaoAutomatica": True}))
    perto = criado(conta.post(url, {"produto": "C perto", "valorMensal": 50, "dataInicio": HOJE.isoformat(), "prazoMeses": 1}))
    longe = criado(conta.post(url, {"produto": "D longe", "valorMensal": 10, "dataInicio": HOJE.isoformat(), "prazoMeses": 36}))
    sem_prazo = criado(conta.post(url, {"produto": "E sem prazo", "valorMensal": 1}))
    acabou = criado(conta.post(url, {"produto": "F acabou", "valorMensal": 999, "status": "CANCELADO", "dataFim": "2025-01-31",
                                     "dataInicio": "2019-02-01", "prazoMeses": 12}))
    d = _contratos(conta, cli)
    por_id = {i["id"]: i for i in d["itens"]}
    fim_vencido = somar_meses(antigo, 12)
    assert (por_id[vencido]["vencimento"], por_id[vencido]["vencido"], por_id[vencido]["alerta"]) == (fim_vencido.isoformat(), True, True)
    assert por_id[vencido]["diasParaVencer"] == (fim_vencido - HOJE).days < 0
    assert (por_id[renova]["vencimento"], por_id[renova]["vencido"], por_id[renova]["alerta"]) == (
        somar_meses(antigo, 24).isoformat(), False, False)
    assert (por_id[perto]["vencido"], por_id[perto]["alerta"]) == (False, True)  # vence em menos de 60 dias
    assert (por_id[longe]["vencido"], por_id[longe]["alerta"]) == (False, False)
    assert por_id[sem_prazo]["vencimento"] is None and por_id[sem_prazo]["alerta"] is False
    assert (por_id[acabou]["status"], por_id[acabou]["dataFim"], por_id[acabou]["vencimento"]) == ("CANCELADO", "2025-01-31", None)
    assert d["totais"] == {"total": 6, "ativos": 5, "valorMensalAtivo": 361.5, "proximoVencimento": fim_vencido.isoformat(),
                           "vencidos": 1, "emAlerta": 2}
    # Ativos primeiro (o que vence antes em cima, sem prazo por último); os que acabaram no fim.
    assert [i["id"] for i in d["itens"]] == [vencido, perto, renova, longe, sem_prazo, acabou]
    # "Cliente desde" = o contrato mais antigo, mesmo já cancelado.
    assert conta.get(f"/api/organizacoes/{cli}").json()["organizacao"]["clienteDesde"] == "2019-02-01"
    item = next(i for i in conta.get("/api/organizacoes?q=Cliente dos totais").json()["itens"] if i["id"] == cli)
    assert (item["contratosAtivos"], item["valorMensalContratos"]) == (5, 361.5)


# ---------------------------------------------------------------- integração


def test_integracao_cria_atualiza_sem_duplicar_e_marca_cliente(cliente, nova_conta):
    a = nova_conta("Empresa A")
    api = ComChave(cliente, nova_chave(a))
    assert a.post("/api/integracao/v1/contratos", []).status_code == 401  # login de pessoa não abre a integração
    produto = a.post("/api/produtos", {"nome": "link 500mb", "precoMensal": 100})
    ja_existia = _cliente(a, "Oficina do Zé", documento="11.222.333/0001-44")  # prospect cadastrado na tela

    lote = [
        {"codigoExterno": "C-1", "empresa": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90", "numero": "2024/001",
         "produto": "Link 500MB", "valorMensal": "R$ 1.200,50", "valorInstalacao": 300, "quantidade": 2,
         "dataInicio": "15/03/2024", "prazoMeses": 24, "renovacaoAutomatica": True, "status": "Ativo"},
        {"codigoExterno": "C-2", "empresa": "Padaria Central", "cnpj": "12345678000190", "produto": "Telefonia",
         "valorMensal": 300, "dataInicio": "2023-01-10", "prazoMeses": "12", "renovacaoAutomatica": "não",
         "status": "Cancelado", "dataFim": "10/01/2024"},
        {"codigoExterno": "C-3", "cnpj": "11222333000144", "produto": "Suporte", "valorMensal": "80,00", "dataInicio": "2025-06-01"},
        {"codigoExterno": "C-4", "produto": "Sem cliente"},
        {"codigoExterno": "C-5", "empresa": "Padaria Central LTDA", "produto": "Link", "status": "Suspenso"},
        {"codigoExterno": "C-6", "empresa": "Só encerrado SA", "produto": "Link", "status": "Encerrado", "dataInicio": "2021-01-01",
         "dataFim": "2022-01-01"},
        None,
    ]
    r = api.post("/api/integracao/v1/contratos", lote)
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["recebidos"], d["criados"], d["atualizados"], d["erros"]) == (7, 4, 0, 3)
    assert [i["acao"] for i in d["itens"]] == ["CRIADO", "CRIADO", "CRIADO", "ERRO", "ERRO", "CRIADO", "ERRO"]
    assert d["itens"][3] == {"linha": 4, "codigoExterno": "C-4", "id": None, "acao": "ERRO",
                             "erro": "Informe a empresa ou o CNPJ do cliente."}
    assert d["itens"][4]["erro"] == "Status de contrato desconhecido: Suspenso (use Ativo, Encerrado ou Cancelado)"
    assert d["itens"][6]["erro"] == "Item vazio."

    # A empresa foi achada pelo CNPJ (uma só) e cadastrada como CLIENTE, desde o contrato mais antigo.
    padarias = a.get("/api/organizacoes?q=Padaria").json()["itens"]
    assert len(padarias) == 1
    padaria = padarias[0]
    assert (padaria["situacao"], padaria["clienteDesde"], padaria["documento"]) == ("CLIENTE", "2023-01-10", "12345678000190")
    assert (padaria["contratosAtivos"], padaria["valorMensalContratos"]) == (1, 1200.5)
    ficha = _contratos(a, padaria["id"])
    c1, c2 = ficha["itens"]
    assert (c1["codigoExterno"], c1["numero"], c1["valorMensal"], c1["valorInstalacao"], c1["quantidade"], c1["dataInicio"],
            c1["prazoMeses"], c1["renovacaoAutomatica"], c1["status"]) == ("C-1", "2024/001", 1200.5, 300, 2, "2024-03-15", 24, True, "ATIVO")
    assert (c2["codigoExterno"], c2["status"], c2["dataFim"], c2["renovacaoAutomatica"], c2["prazoMeses"]) == (
        "C-2", "CANCELADO", "2024-01-10", False, 12)
    if produto.status_code == 201:  # o nome casou com o Portfólio (sem diferenciar maiúsculas)
        assert c1["produtoId"] == produto.json()["id"] and c2["produtoId"] is None
    # O prospect que já existia virou cliente com o contrato ativo; a empresa nova só com contrato encerrado também entra como cliente.
    o = a.get(f"/api/organizacoes/{ja_existia}").json()["organizacao"]
    assert (o["situacao"], o["clienteDesde"]) == ("CLIENTE", "2025-06-01")
    so_encerrado = a.get("/api/organizacoes?q=Só encerrado").json()["itens"][0]
    assert (so_encerrado["situacao"], so_encerrado["clienteDesde"], so_encerrado["contratosAtivos"]) == ("CLIENTE", "2021-01-01", 0)
    assert [e["codigoExterno"] for e in eventos_de(a, "contrato.criado")] == ["C-1", "C-2", "C-3", "C-6"]

    # Reenvio: atualiza pelo código, não duplica; campo que não veio mantém o valor.
    r = api.post("/api/integracao/v1/contratos", [
        {"codigoExterno": "C-1", "valorMensal": 1500},
        {"codigoExterno": "C-3", "cnpj": "11222333000144", "status": "encerrado", "dataFim": "2026-11-30"},
        lote[1]])
    d = r.json()
    assert (d["criados"], d["atualizados"], d["erros"]) == (0, 3, 0), d
    assert contar("select count(*) from contratos where empresa_id = :e", e=a.empresa_id) == 4
    c1 = next(i for i in _contratos(a, padaria["id"])["itens"] if i["codigoExterno"] == "C-1")
    assert (c1["valorMensal"], c1["produto"], c1["numero"], c1["prazoMeses"], c1["renovacaoAutomatica"], c1["status"]) == (
        1500, "Link 500MB", "2024/001", 24, True, "ATIVO")
    c3 = _contratos(a, ja_existia)["itens"][0]
    assert (c3["status"], c3["dataFim"], c3["produto"], c3["valorMensal"]) == ("ENCERRADO", "2026-11-30", "Suporte", 80)
    assert [e["codigoExterno"] for e in eventos_de(a, "contrato.encerrado")] == ["C-2", "C-6", "C-3"]

    # Sem código externo, o número do contrato no mesmo cliente evita duplicar.
    sem_codigo = [{"empresa": "Padaria Central LTDA", "numero": "2025/777", "produto": "Wi-Fi", "valorMensal": 90}]
    assert api.post("/api/integracao/v1/contratos", sem_codigo).json()["criados"] == 1
    r = api.post("/api/integracao/v1/contratos", [{**sem_codigo[0], "valorMensal": 95}]).json()
    assert (r["criados"], r["atualizados"]) == (0, 1)
    assert contar("select count(*) from contratos where empresa_id = :e", e=a.empresa_id) == 5

    # Limites do lote.
    assert api.post("/api/integracao/v1/contratos", []).json() == {"erro": "Nenhum registro recebido."}
    r = api.post("/api/integracao/v1/contratos", [{"produto": "x"}] * 501)
    assert r.status_code == 400 and r.json() == {"erro": "Máximo de 500 registros por chamada. Divida em lotes."}


def eventos_de(conta, tipo: str) -> list[dict]:
    with transacao(conta.empresa_id) as s:
        return [l[0] for l in s.execute(text("select dados from eventos where tipo = :t order by id"), {"t": tipo})]


# ---------------------------------------------------------------- isolamento entre empresas


def test_isolamento_entre_empresas(cliente, nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    cli_a = _cliente(a, "Cliente da A", documento="12.345.678/0001-90")
    c_a = criado(a.post(f"/api/organizacoes/{cli_a}/contratos", {"produto": "Link da A", "valorMensal": 500}))

    # Pela API: o cliente e o contrato da A não existem para a B.
    assert b.get(f"/api/organizacoes/{cli_a}/contratos").status_code == 404
    assert b.post(f"/api/organizacoes/{cli_a}/contratos", {"produto": "Invasão"}).status_code == 404
    for r in (b.put(f"/api/contratos/{c_a}", {"produto": "Invadido"}), b.post(f"/api/contratos/{c_a}/encerrar"),
              b.delete(f"/api/contratos/{c_a}")):
        assert r.status_code == 404 and r.json() == NAO_ACHOU

    # Pela integração: o mesmo código externo e o mesmo CNPJ nas duas empresas não se misturam.
    item = {"codigoExterno": "X-1", "empresa": "Cliente da A", "cnpj": "12345678000190", "produto": "Link", "valorMensal": 10}
    api_a, api_b = ComChave(cliente, nova_chave(a)), ComChave(cliente, nova_chave(b))
    assert api_a.post("/api/integracao/v1/contratos", [item]).json()["criados"] == 1
    r = api_b.post("/api/integracao/v1/contratos", [{**item, "valorMensal": 77}]).json()
    assert (r["criados"], r["atualizados"]) == (1, 0)  # criou o da B (e o cliente dela), não atualizou o da A
    assert [i["valorMensal"] for i in _contratos(a, cli_a)["itens"]] == [10, 500]
    cli_b = b.get("/api/organizacoes?q=Cliente da A").json()["itens"][0]["id"]
    assert cli_b != cli_a and [i["valorMensal"] for i in _contratos(b, cli_b)["itens"]] == [77]

    # No banco (sem passar pela API): consulta sem filtro só vê a própria empresa e não altera a da outra.
    with transacao(b.empresa_id) as s:
        assert {l[0] for l in s.execute(text("select empresa_id from contratos"))} == {b.empresa_id}
        assert s.execute(text("update contratos set valor_mensal = 0 where id = :i"), {"i": c_a}).rowcount == 0
        assert s.execute(text("delete from contratos where empresa_id = :a"), {"a": a.empresa_id}).rowcount == 0
    assert _contratos(a, cli_a)["totais"]["valorMensalAtivo"] == 510
