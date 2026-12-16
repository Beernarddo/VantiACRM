"""Faturamento mensal por cliente: série e comparações da ficha, lançamento à mão com permissões, resumo
(quedas e altas) no escopo de cada papel, entrada por integração, totais na Carteira e isolamento."""
import datetime as dt

import pytest
from sqlalchemy import text

from apoio_clientes import criado, eventos
from apoio_integracoes import ComChave, contar, nova_chave
from vantia.modulos.faturamento.servico import ler_mes, mais_meses, rotulo
from vantia.nucleo.db import transacao
from vantia.nucleo.erros import NegocioException

ESTE = dt.date.today().replace(day=1)
SEM_ACESSO = {"erro": "Só o responsável pelo cliente ou o gestor dele lança o faturamento."}


def m(n: int) -> str:
    """O mês a `n` meses deste, como a API escreve ("2026-07")."""
    return rotulo(mais_meses(ESTE, n))


def _cliente(conta, nome: str, responsavel_id: int | None = None, **mais) -> int:
    return criado(conta.post("/api/organizacoes", {"nome": nome, "responsavelId": responsavel_id, **mais}))


def _fat(quem, cliente_id: int, mais: str = "") -> dict:
    r = quem.get(f"/api/organizacoes/{cliente_id}/faturamento{mais}")
    assert r.status_code == 200, r.text
    return r.json()


def _lancar(quem, cliente_id: int, mes: str, valor, contrato_id: int | None = None):
    corpo = {"mes": mes, "valor": valor}
    if contrato_id is not None:
        corpo["contratoId"] = contrato_id
    return quem.put(f"/api/organizacoes/{cliente_id}/faturamento", corpo)


def _na_carteira(quem, cliente_id: int, q: str) -> dict:
    return next(i for i in quem.get(f"/api/organizacoes?q={q}").json()["itens"] if i["id"] == cliente_id)


# ---------------------------------------------------------------- mês


def test_formatos_de_mes():
    julho = dt.date(2026, 7, 1)
    for s in ("2026-07", "2026-7", "07/2026", "7/2026", "07/26", "jul/26", "Jul/2026", "JUL-26", "julho/2026", "julho de 2026",
              "2026-07-01", "2026-07-15T10:00:00", "01/07/2026", " 2026-07 "):
        assert ler_mes(s) == julho, s
    assert ler_mes("mar/25") == dt.date(2025, 3, 1) and ler_mes("março/2025") == dt.date(2025, 3, 1)
    assert ler_mes("dez/24") == dt.date(2024, 12, 1) and ler_mes(None) is None and ler_mes("  ") is None
    for s in ("13/2026", "2026-00", "xyz/26", "julho", "2026", "ontem"):
        with pytest.raises(NegocioException) as e:
            ler_mes(s)
        assert e.value.mensagem == f'Mês inválido em "mes": {s} (use aaaa-mm ou mm/aaaa)'
    assert mais_meses(dt.date(2026, 1, 1), -1) == dt.date(2025, 12, 1) and mais_meses(dt.date(2025, 12, 1), 13) == dt.date(2027, 1, 1)


# ---------------------------------------------------------------- série e comparações


def test_serie_e_comparacoes(conta):
    cli = _cliente(conta, "Mercado Sol LTDA")
    vazio = _fat(conta, cli)
    assert (vazio["podeVer"], vazio["podeEditar"], vazio["ultimoMes"], vazio["valorUltimoMes"], vazio["porContrato"]) == (
        True, True, None, None, [])
    assert [i["mes"] for i in vazio["meses"]] == [m(n) for n in range(-12, 1)] and all(i["valor"] is None for i in vazio["meses"])
    assert vazio["variacaoMesAnterior"] is None and vazio["media3Meses"] is None

    contrato = criado(conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Link 500MB", "numero": "2026/001", "valorMensal": 1000}))
    for mes, valor, c in [(m(-13), 800, None), (m(-4), 900, None), (m(-3), 1000, None), (m(-2), 1200, None),
                          (m(-1), 1000, contrato), (m(-1), 500.5, None)]:
        assert _lancar(conta, cli, mes, valor, c).status_code == 200

    d = _fat(conta, cli)
    # A série termina no último mês com dado (o mês passado), não no mês corrente.
    assert d["ultimoMes"] == m(-1) and [i["mes"] for i in d["meses"]] == [m(n) for n in range(-13, 0)]
    # Antes do primeiro mês com dado não existe valor; depois dele, mês sem lançamento é zero.
    assert [i["valor"] for i in d["meses"]] == [800, 0, 0, 0, 0, 0, 0, 0, 0, 900, 1000, 1200, 1500.5]
    assert (d["valorUltimoMes"], d["valorMesAnterior"], d["valorAnoAnterior"]) == (1500.5, 1200, 800)
    assert d["variacaoMesAnterior"] == {"valor": 300.5, "pct": 25} and d["variacaoAnoAnterior"] == {"valor": 700.5, "pct": 87.6}
    assert d["media3Meses"] == 1233.5 and d["media12Meses"] == 383.38  # (900 + 1000 + 1200 + 1500,50) / 12
    assert d["porContrato"] == [
        {"contratoId": contrato, "numero": "2026/001", "produto": "Link 500MB", "valor": 1000, "origem": "manual"},
        {"contratoId": None, "numero": None, "produto": None, "valor": 500.5, "origem": "manual"}]

    # ?meses= corta a série (as comparações não mudam); fora da faixa, vale o limite.
    curto = _fat(conta, cli, "?meses=3")
    assert [i["mes"] for i in curto["meses"]] == [m(-3), m(-2), m(-1)] and curto["valorAnoAnterior"] == 800
    assert len(_fat(conta, cli, "?meses=0")["meses"]) == 1 and len(_fat(conta, cli, "?meses=999")["meses"]) == 60

    # Cliente com menos de 12 meses de história: a média usa só os meses que existem; sem ano anterior.
    novo = _cliente(conta, "Cliente novo")
    _lancar(conta, novo, m(-1), 100)
    _lancar(conta, novo, m(0), 300)
    d = _fat(conta, novo)
    assert (d["ultimoMes"], d["valorAnoAnterior"], d["variacaoAnoAnterior"], d["media3Meses"], d["media12Meses"]) == (
        m(0), None, None, 200, 200)
    assert d["variacaoMesAnterior"] == {"valor": 200, "pct": 200} and d["meses"][0]["valor"] is None
    # Mês anterior zerado: há diferença em valor, mas não há percentual.
    _lancar(conta, novo, m(-1), 0)
    assert _fat(conta, novo)["variacaoMesAnterior"] == {"valor": 300, "pct": None}


# ---------------------------------------------------------------- lançamento manual e permissões


def test_lancamento_manual_com_permissoes(conta):
    dono, outro, gestor = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    cli, alheio = _cliente(conta, "Padaria Central LTDA", dono.id), _cliente(conta, "Oficina do Zé", outro.id)
    url = f"/api/organizacoes/{cli}/faturamento"
    contrato_alheio = criado(conta.post(f"/api/organizacoes/{alheio}/contratos", {"produto": "Link"}))

    # Validações.
    for corpo, msg in [({"valor": 10}, "Informe o mês do faturamento."),
                       ({"mes": "ontem", "valor": 10}, 'Mês inválido em "mes": ontem (use aaaa-mm ou mm/aaaa)'),
                       ({"mes": m(1), "valor": 10}, f"O mês do faturamento não pode ser no futuro: {m(1)}"),
                       ({"mes": m(0), "valor": -1}, "Valor do faturamento inválido."),
                       ({"mes": m(0), "valor": 12345678901234}, "Valor do faturamento inválido."),
                       ({"mes": m(0), "valor": 10, "contratoId": contrato_alheio}, "Este contrato não é deste cliente."),
                       ({"mes": m(0), "valor": 10, "contratoId": 999999}, "Este contrato não é deste cliente.")]:
        r = dono.put(url, corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, corpo
    assert conta.put("/api/organizacoes/999999/faturamento", {"mes": m(0), "valor": 1}).json() == {"erro": "Cliente não encontrado."}
    assert conta.get("/api/organizacoes/999999/faturamento").status_code == 404

    # O responsável lança; lançar de novo o mesmo mês substitui (não soma); o mês atual vale.
    r = _lancar(dono, cli, m(0), 1000)
    assert r.status_code == 200 and r.json()["valorUltimoMes"] == 1000 and r.json()["ultimoMes"] == m(0)
    assert _lancar(dono, cli, m(0), 1250.75).json()["valorUltimoMes"] == 1250.75
    assert contar("select count(*) from faturamentos where organizacao_id = :o", o=cli) == 1

    # Vendedor de outro cliente não vê nem lança (a ficha ele abre: é base comum). Na Carteira, o mesmo sigilo.
    assert _fat(outro, cli) == {"podeVer": False, "podeEditar": False, "meses": [], "ultimoMes": None}
    r = _lancar(outro, cli, m(0), 1)
    assert r.status_code == 403 and r.json() == SEM_ACESSO
    assert _fat(dono, cli)["valorUltimoMes"] == 1250.75
    assert _na_carteira(dono, cli, "Padaria Central")["faturamentoUltimoMes"] == 1250.75
    alheia = _na_carteira(outro, cli, "Padaria Central")
    assert (alheia["faturamentoMes"], alheia["faturamentoUltimoMes"], alheia["faturamentoMesAnterior"],
            alheia["faturamentoVariacaoPct"]) == (None, None, None, None)

    # Gestão lança e corrige; valor nulo apaga o mês.
    assert _lancar(gestor, cli, m(-1), 500).json()["valorMesAnterior"] == 500
    r = _lancar(gestor, cli, m(0), None)
    assert r.status_code == 200 and (r.json()["ultimoMes"], r.json()["valorUltimoMes"]) == (m(-1), 500)
    assert _lancar(gestor, cli, m(0), None).status_code == 200  # apagar o que não existe não é erro
    assert contar("select count(*) from faturamentos where organizacao_id = :o", o=cli) == 1

    # Um evento por lançamento, com o total do cliente no mês e o responsável pelo CLIENTE como dono.
    evs = eventos(conta, "faturamento.")
    assert [(e[0], e[1]["mes"], e[1]["valor"]) for e in evs] == [
        ("faturamento.lancado", m(0), 1000), ("faturamento.lancado", m(0), 1250.75), ("faturamento.lancado", m(-1), 500),
        ("faturamento.lancado", m(0), 0), ("faturamento.lancado", m(0), 0)]
    assert all(e[2] == dono.id and e[1]["organizacaoId"] == cli and e[1]["responsavelId"] == dono.id for e in evs)

    # Cliente ainda sem responsável: qualquer um da equipe cuida (a regra do pós-venda).
    with transacao(conta.empresa_id) as s:
        s.execute(text("update organizacoes set responsavel_id = null where id = :i"), {"i": cli})
    assert _lancar(outro, cli, m(0), 70).status_code == 200 and _fat(outro, cli)["podeVer"] is True


def test_excluir_contrato_e_juntar_duplicado_nao_perdem_faturamento(conta):
    cli = _cliente(conta, "Cliente dos contratos")
    c1 = criado(conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Link"}))
    c2 = criado(conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Telefonia"}))
    for valor, c in [(100, c1), (200, c2), (50, None)]:
        _lancar(conta, cli, m(0), valor, c)
    _lancar(conta, cli, m(-1), 80, c1)
    # Excluir o contrato não trava (o índice único do "sem contrato") nem perde o que ele faturou.
    assert conta.delete(f"/api/contratos/{c1}").status_code == 204
    assert conta.delete(f"/api/contratos/{c2}").status_code == 204
    d = _fat(conta, cli)
    assert (d["valorUltimoMes"], d["valorMesAnterior"]) == (350, 80)
    assert d["porContrato"] == [{"contratoId": None, "numero": None, "produto": None, "valor": 350, "origem": "manual"}]

    # Juntar um duplicado: o faturamento dele vem junto, somando onde os dois têm o mesmo mês.
    duplicado = _cliente(conta, "Cliente dos contratos LTDA")
    c3 = criado(conta.post(f"/api/organizacoes/{duplicado}/contratos", {"produto": "Wi-Fi"}))
    for mes, valor, c in [(m(0), 10, None), (m(0), 5, c3), (m(-2), 40, None)]:
        _lancar(conta, duplicado, mes, valor, c)
    assert conta.post(f"/api/organizacoes/{cli}/mesclar", {"duplicadoId": duplicado}).status_code == 200
    d = _fat(conta, cli)
    assert [i["valor"] for i in d["meses"]][-3:] == [40, 80, 365]
    assert sorted((i["contratoId"] or 0, i["valor"]) for i in d["porContrato"]) == [(0, 360), (c3, 5)]


# ---------------------------------------------------------------- resumo (quedas e altas)


def test_resumo_com_quedas_e_altas_no_escopo_de_cada_papel(conta):
    v1, v2, gestor = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    a, b = _cliente(conta, "A caiu", v1.id), _cliente(conta, "B pequeno", v1.id)
    c, d = _cliente(conta, "C subiu", v2.id), _cliente(conta, "D novo", v2.id)
    e = _cliente(conta, "E sumiu")
    with transacao(conta.empresa_id) as s:  # sem responsável (cadastrar pela tela põe quem cadastrou)
        s.execute(text("update organizacoes set responsavel_id = null where id = :i"), {"i": e})
    for cli, mes, valor in [(a, m(-13), 2000), (a, m(-2), 1000), (a, m(-1), 400),
                            (b, m(-2), 299.99), (b, m(-1), 0),      # caiu, mas faturava menos de R$ 300: fora das quedas
                            (c, m(-2), 500), (c, m(-1), 900),
                            (d, m(-1), 300),                        # não faturava: alta sem percentual
                            (e, m(-2), 1000)]:                      # faturava e não tem nada no mês: caiu para zero
        assert _lancar(conta, cli, mes, valor).status_code == 200

    def resumo(quem, mes: str | None = None) -> dict:
        r = quem.get("/api/faturamento/resumo" + ("" if mes is None else f"?mes={mes}"))
        assert r.status_code == 200, r.text
        return r.json()

    def nomes(lista) -> list[tuple]:
        return [(i["organizacao"], i["variacao"], i["variacaoPct"]) for i in lista]

    # Administrador: tudo. Sem `mes`, o último mês com dado.
    r = resumo(conta)
    assert (r["mes"], r["mesAnterior"], r["mesAnoAnterior"]) == (m(-1), m(-2), m(-13))
    assert (r["total"], r["totalMesAnterior"], r["totalAnoAnterior"]) == (1600, 2799.99, 2000)
    assert r["variacaoMesAnterior"] == {"valor": -1199.99, "pct": -42.9} and r["variacaoAnoAnterior"] == {"valor": -400, "pct": -20}
    assert (r["clientes"], r["clientesMesAnterior"], r["minimoParaQueda"]) == (3, 4, 300)
    assert nomes(r["quedas"]) == [("E sumiu", -1000, -100), ("A caiu", -600, -60)]
    assert nomes(r["altas"]) == [("C subiu", 400, 80), ("D novo", 300, None)]
    assert r["quedas"][1] == {"organizacaoId": a, "organizacao": "A caiu", "responsavel": {"id": v1.id, "nome": r["quedas"][1]["responsavel"]["nome"]},
                              "valor": 400, "valorMesAnterior": 1000, "variacao": -600, "variacaoPct": -60}
    assert r["quedas"][0]["responsavel"] is None and r["quedas"][0]["valor"] == 0

    # Vendedor: só a carteira dele (cliente sem responsável não é carteira de ninguém).
    r1 = resumo(v1)
    assert (r1["total"], r1["totalMesAnterior"], r1["totalAnoAnterior"], r1["clientes"]) == (400, 1299.99, 2000, 1)
    assert nomes(r1["quedas"]) == [("A caiu", -600, -60)] and r1["altas"] == []
    r2 = resumo(v2)
    assert (r2["total"], r2["totalMesAnterior"], r2["clientes"]) == (1200, 500, 2)
    assert r2["quedas"] == [] and nomes(r2["altas"]) == [("C subiu", 400, 80), ("D novo", 300, None)]

    # Gestor sem time vê tudo; com time, só o time (ele + a equipe).
    assert resumo(gestor)["total"] == 1600
    assert conta.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id}).status_code == 200
    rg = resumo(gestor)
    assert (rg["total"], rg["clientes"]) == (400, 1) and nomes(rg["quedas"]) == [("A caiu", -600, -60)] and rg["altas"] == []

    # Mês escolhido (aceita os mesmos formatos); mês sem nada responde zerado.
    r = resumo(conta, m(-2))
    assert (r["mes"], r["total"], r["totalMesAnterior"], r["clientes"]) == (m(-2), 2799.99, 0, 4)
    assert r["variacaoMesAnterior"] == {"valor": 2799.99, "pct": None} and r["quedas"] == [] and len(r["altas"]) == 4
    mes_br = f"{m(-1)[5:]}/{m(-1)[:4]}"
    assert resumo(conta, mes_br)["mes"] == m(-1)
    r = resumo(conta, "2001-01")
    assert (r["total"], r["clientes"], r["quedas"], r["altas"]) == (0, 0, [], [])
    assert conta.get("/api/faturamento/resumo?mes=ontem").status_code == 400

    # No máximo 10 em cada lista.
    for i in range(12):
        cli = _cliente(conta, f"Lote {i:02d}")
        _lancar(conta, cli, m(-2), 1000 + i)
        _lancar(conta, cli, m(-1), 5000 + 10 * i if i % 2 else 0)
    r = resumo(conta)
    assert len(r["quedas"]) == 8 and len(r["altas"]) == 8  # 6 do lote + 2 de antes, em cada lista
    for i in range(12, 18):
        cli = _cliente(conta, f"Lote {i:02d}")
        _lancar(conta, cli, m(-2), 1000 + i)
        _lancar(conta, cli, m(-1), 5000 + 10 * i if i % 2 else 0)
    r = resumo(conta)
    assert len(r["quedas"]) == 10 and len(r["altas"]) == 10
    assert r["quedas"][0]["variacao"] == -1016 and r["altas"][0]["variacao"] == 4000 + 9 * 17


def test_resumo_sem_faturamento_nenhum(conta):
    r = conta.get("/api/faturamento/resumo").json()
    assert (r["mes"], r["total"], r["totalMesAnterior"], r["clientes"], r["quedas"], r["altas"]) == (m(0), 0, 0, 0, [], [])
    assert r["variacaoMesAnterior"] == {"valor": 0, "pct": None}


# ---------------------------------------------------------------- carteira


def test_totais_na_carteira(conta):
    cresceu, caiu = _cliente(conta, "Carteira cresceu"), _cliente(conta, "Carteira caiu")
    buraco, um_mes, nada = _cliente(conta, "Carteira buraco"), _cliente(conta, "Carteira um mes"), _cliente(conta, "Carteira nada")
    contrato = criado(conta.post(f"/api/organizacoes/{cresceu}/contratos", {"produto": "Link"}))
    for cli, mes, valor, c in [(cresceu, m(-3), 999, None), (cresceu, m(-2), 1000, None), (cresceu, m(-1), 700, contrato),
                               (cresceu, m(-1), 550, None),
                               (caiu, m(-1), 800, None), (caiu, m(0), 200, None),
                               (buraco, m(-3), 500, None), (buraco, m(-1), 100, None),  # não faturou no mês imediatamente anterior
                               (um_mes, m(-1), 42.5, None)]:
        assert _lancar(conta, cli, mes, valor, c).status_code == 200
    itens = {i["id"]: i for i in conta.get("/api/organizacoes?q=Carteira").json()["itens"]}

    def campos(cli) -> tuple:
        i = itens[cli]
        return i["faturamentoMes"], i["faturamentoUltimoMes"], i["faturamentoMesAnterior"], i["faturamentoVariacaoPct"]

    assert campos(cresceu) == (m(-1), 1250, 1000, 25)  # soma dos contratos do mês
    assert campos(caiu) == (m(0), 200, 800, -75)
    assert campos(buraco) == (m(-1), 100, 0, None)
    assert campos(um_mes) == (m(-1), 42.5, None, None)
    assert campos(nada) == (None, None, None, None)
    # Os campos dos contratos continuam lá.
    assert itens[cresceu]["contratosAtivos"] == 1


# ---------------------------------------------------------------- integração


def test_integracao_substitui_sem_somar_e_responde_linha_a_linha(cliente, nova_conta):
    a = nova_conta("Empresa A")
    api = ComChave(cliente, nova_chave(a))
    url = "/api/integracao/v1/faturamento"
    assert a.post(url, []).status_code == 401  # login de pessoa não abre a integração
    ja_existia = _cliente(a, "Oficina do Zé", documento="11.222.333/0001-44")
    contrato = criado(a.post(f"/api/organizacoes/{ja_existia}/contratos", {"produto": "Suporte", "numero": "2025/010"}))
    with transacao(a.empresa_id) as s:
        s.execute(text("update contratos set codigo_externo = 'C-9' where id = :i"), {"i": contrato})
    ano, mes = m(-1)[:4], m(-1)[5:]
    nomes_mes = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

    lote = [
        {"empresa": "Padaria Central LTDA", "cnpj": "12.345.678/0001-90", "mes": m(-1), "valor": "R$ 1.200,50", "origem": "ERP"},
        {"cnpj": "12345678000190", "mes": f"{mes}/{ano}", "valor": 300, "origem": "ERP"},           # mesmo cliente e mês: substitui
        {"empresa": "Padaria Central", "cnpj": "12345678000190", "mes": f"{nomes_mes[int(m(-2)[5:]) - 1]}/{m(-2)[2:4]}", "valor": "950,00"},
        {"cnpj": "11222333000144", "mes": f"{m(-1)}-01", "valor": 80, "contrato": "2025/010"},      # contrato pelo número
        {"cnpj": "11222333000144", "mes": m(-1), "valor": "20.5", "contrato": "C-9"},               # o mesmo, pelo código externo
        {"cnpj": "11222333000144", "mes": m(-1), "valor": 7},                                       # sem contrato: outra linha do mês
        {"empresa": "Padaria Central LTDA", "mes": m(1), "valor": 10},
        {"mes": m(-1), "valor": 10},
        {"empresa": "Padaria Central LTDA", "valor": 10},
        {"empresa": "Padaria Central LTDA", "mes": "ontem", "valor": 10},
        {"empresa": "Padaria Central LTDA", "mes": m(-1)},
        {"empresa": "Padaria Central LTDA", "mes": m(-1), "valor": "10-20"},
        {"empresa": "Padaria Central LTDA", "mes": m(-1), "valor": -5},
        {"cnpj": "11222333000144", "mes": m(-1), "valor": 5, "contrato": "NAO-EXISTE"},
        {"cnpj": "99999999000199", "mes": m(-1), "valor": 5},
        {"empresa": "Erro não cadastra SA", "mes": m(-1), "valor": 5, "contrato": "X-1"},
        None,
    ]
    r = api.post(url, lote)
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["recebidos"], d["criados"], d["atualizados"], d["erros"]) == (17, 4, 2, 11)
    assert [i["acao"] for i in d["itens"]] == ["CRIADO", "ATUALIZADO", "CRIADO", "CRIADO", "ATUALIZADO", "CRIADO"] + ["ERRO"] * 11
    assert [i["erro"] for i in d["itens"][6:]] == [
        f"O mês do faturamento não pode ser no futuro: {m(1)}",
        "Informe a empresa ou o CNPJ do cliente.",
        "Informe o mês do faturamento.",
        'Mês inválido em "mes": ontem (use aaaa-mm ou mm/aaaa)',
        "Informe o valor faturado.",
        'Valor inválido em "valor": 10-20',
        "Valor do faturamento inválido.",
        "Contrato NAO-EXISTE não encontrado neste cliente (use o número ou o código externo do contrato).",
        "Empresa com CNPJ 99999999000199 não está cadastrada: informe o nome da empresa.",
        "Contrato X-1 não encontrado neste cliente (use o número ou o código externo do contrato).",
        "Item vazio."]
    assert d["itens"][0]["linha"] == 1 and d["itens"][0]["id"] == d["itens"][1]["id"] and d["itens"][6]["id"] is None
    assert d["itens"][3]["id"] == d["itens"][4]["id"] != d["itens"][5]["id"]

    # O cliente foi achado pelo CNPJ (um só), cadastrado como CLIENTE; o segundo envio do mês substituiu o primeiro.
    padarias = a.get("/api/organizacoes?q=Padaria").json()["itens"]
    assert len(padarias) == 1 and padarias[0]["situacao"] == "CLIENTE" and padarias[0]["documento"] == "12345678000190"
    padaria = padarias[0]["id"]
    assert (padarias[0]["faturamentoMes"], padarias[0]["faturamentoUltimoMes"], padarias[0]["faturamentoMesAnterior"]) == (m(-1), 300, 950)
    f = _fat(a, padaria)
    assert (f["valorUltimoMes"], f["valorMesAnterior"]) == (300, 950)
    assert f["porContrato"] == [{"contratoId": None, "numero": None, "produto": None, "valor": 300, "origem": "ERP"}]
    # Linha com erro não cadastra a empresa dela.
    assert a.get("/api/organizacoes?q=Erro não cadastra").json()["itens"] == []
    # No cliente que já existia: o contrato (20,50, substituído) + o sem contrato (7).
    f = _fat(a, ja_existia)
    assert f["valorUltimoMes"] == 27.5
    assert f["porContrato"] == [{"contratoId": contrato, "numero": "2025/010", "produto": "Suporte", "valor": 20.5, "origem": None},
                                {"contratoId": None, "numero": None, "produto": None, "valor": 7, "origem": None}]

    # Um evento por CLIENTE e mês (não por linha), com o total do cliente no mês.
    evs = eventos(a, "faturamento.")
    assert sorted((e[1]["organizacaoId"], e[1]["mes"], e[1]["valor"]) for e in evs) == sorted(
        [(padaria, m(-1), 300), (padaria, m(-2), 950), (ja_existia, m(-1), 27.5)])

    # Reenviar a carga inteira não soma nem duplica.
    r = api.post(url, lote[:6]).json()
    assert (r["criados"], r["atualizados"], r["erros"]) == (0, 6, 0)
    assert contar("select count(*) from faturamentos where empresa_id = :e", e=a.empresa_id) == 4
    assert contar("select sum(valor) from faturamentos where empresa_id = :e", e=a.empresa_id) == 1277.5
    assert _fat(a, padaria)["valorUltimoMes"] == 300

    # Limites do lote.
    assert api.post(url, []).json() == {"erro": "Nenhum registro recebido."}
    r = api.post(url, [{"empresa": "x", "mes": m(0), "valor": 1}] * 501)
    assert r.status_code == 400 and r.json() == {"erro": "Máximo de 500 registros por chamada. Divida em lotes."}
    assert api.post(url, [{"empresa": "Limite SA", "mes": m(0), "valor": 1}] * 500).json()["erros"] == 0
    assert contar("select count(*) from faturamentos f join organizacoes o on o.id = f.organizacao_id where o.nome = 'Limite SA'") == 1


def test_conector_tem_o_destino_faturamento():
    from vantia.modulos.conexao.servico import DESTINOS, campos_dos_destinos
    from vantia.modulos.faturamento.recebimento import FaturamentoEntrada

    d = campos_dos_destinos()["FATURAMENTO"]
    assert DESTINOS["FATURAMENTO"]["modelo"] is FaturamentoEntrada
    # Todo campo oferecido na tela existe na entrada (senão o mapa da busca gravaria no vazio).
    assert {c["campo"] for c in d["campos"]} == set(FaturamentoEntrada.model_fields)
    assert d["nome"] == "Faturamento mensal"
    assert [c["campo"] for c in d["campos"]] == ["empresa", "cnpj", "mes", "valor", "contrato", "origem"]


# ---------------------------------------------------------------- isolamento entre empresas


def test_isolamento_entre_empresas(cliente, nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    cli_a = _cliente(a, "Cliente da A", documento="12.345.678/0001-90")
    contrato_a = criado(a.post(f"/api/organizacoes/{cli_a}/contratos", {"produto": "Link da A", "numero": "N-1"}))
    assert _lancar(a, cli_a, m(-1), 500).status_code == 200

    # Pela API: o cliente da A não existe para a B, nem entra no resumo dela.
    assert b.get(f"/api/organizacoes/{cli_a}/faturamento").status_code == 404
    assert _lancar(b, cli_a, m(-1), 1).status_code == 404
    rb = b.get("/api/faturamento/resumo").json()
    assert (rb["total"], rb["clientes"], rb["altas"]) == (0, 0, [])
    # Contrato de outra empresa não serve de contratoId.
    cli_b = _cliente(b, "Cliente da B")
    assert _lancar(b, cli_b, m(-1), 5, contrato_a).json() == {"erro": "Este contrato não é deste cliente."}

    # Pela integração: o mesmo CNPJ nas duas empresas não se mistura.
    item = {"empresa": "Cliente da A", "cnpj": "12345678000190", "mes": m(-1), "valor": 77}
    api_a, api_b = ComChave(cliente, nova_chave(a)), ComChave(cliente, nova_chave(b))
    r = api_b.post("/api/integracao/v1/faturamento", [item, {**item, "contrato": "N-1"}]).json()
    assert [i["acao"] for i in r["itens"]] == ["CRIADO", "ERRO"]  # criou o da B (e o cliente dela); o contrato da A não existe na B
    assert _fat(a, cli_a)["valorUltimoMes"] == 500
    assert api_a.post("/api/integracao/v1/faturamento", [{**item, "valor": 600}]).json()["atualizados"] == 1
    assert _fat(a, cli_a)["valorUltimoMes"] == 600
    homonimo = next(i for i in b.get("/api/organizacoes?q=Cliente da A").json()["itens"])
    assert homonimo["id"] != cli_a and homonimo["faturamentoUltimoMes"] == 77
    assert a.get("/api/faturamento/resumo").json()["total"] == 600 and b.get("/api/faturamento/resumo").json()["total"] == 77

    # No banco (sem passar pela API): consulta sem filtro só vê a própria empresa e não altera a da outra.
    with transacao(b.empresa_id) as s:
        assert {l[0] for l in s.execute(text("select empresa_id from faturamentos"))} == {b.empresa_id}
        assert s.execute(text("update faturamentos set valor = 0 where organizacao_id = :o"), {"o": cli_a}).rowcount == 0
        assert s.execute(text("delete from faturamentos where empresa_id = :a"), {"a": a.empresa_id}).rowcount == 0
    assert _fat(a, cli_a)["valorUltimoMes"] == 600
