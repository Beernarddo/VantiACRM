"""Campos obrigatórios por etapa, esfriando, motivos de perda da lista, automações e prioridades do dia.
(Porte do PlaybookEPrioridadesTest.)"""
import datetime as dt

import pytest

from apoio_vendas import contato, etapas, nova_op, organizacao, sql


def test_campos_obrigatorios_playbook_e_esfriando(conta):
    v = conta.novo_usuario("VENDEDOR")
    prospeccao, qualificacao, proposta, _ = etapas(conta)
    r = conta.put(f"/api/funil/etapas/{proposta}/regras",
                  {"playbook": "Objetivo: apresentar a proposta.", "camposObrigatorios": ["valor", "organizacao"], "diasEsfriar": 5})
    assert r.status_code == 200

    op = nova_op(v, "Link 1GB", etapaId=prospeccao)
    # Pular para Proposta sem valor e empresa: 422 com o que falta. Qualificação não exige nada.
    r = v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": proposta})
    assert r.status_code == 422 and r.json() == {"erro": 'Para avançar para "Proposta", preencha: Valor, Empresa.'}
    assert v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": qualificacao}).status_code == 200
    assert v.put(f"/api/oportunidades/{op}", {"titulo": "Link 1GB", "etapaId": proposta, "valor": 5000}).status_code == 422

    # Preencher e mover na mesma edição passa.
    org = organizacao(conta, "Hotel Azul")
    r = v.put(f"/api/oportunidades/{op}", {"titulo": "Link 1GB", "etapaId": proposta, "valor": 5000, "organizacaoId": org})
    assert r.status_code == 200
    d = v.get(f"/api/oportunidades/{op}").json()["oportunidade"]
    assert d["etapa"]["id"] == proposta and d["esfriando"] is False and d["probabilidade"] == 50
    # Voltar de etapa não cobra nada.
    assert v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": prospeccao}).status_code == 200
    v.post(f"/api/oportunidades/{op}/etapa", {"etapaId": proposta})

    # 6 dias sem atividade numa etapa que esfria em 5: aparece no quadro como esfriando.
    seis = dt.datetime.now() - dt.timedelta(days=6)
    sql(conta, "update oportunidades set atualizado_em = :d where id = :i", d=seis, i=op)
    coluna = v.get("/api/oportunidades/quadro").json()[2]
    card = coluna["oportunidades"][0]
    assert coluna["etapa"]["id"] == proposta and coluna["total"] == 5000
    assert card["esfriando"] is True and card["diasSemAtividade"] == 6
    # Uma atividade concluída hoje "esquenta" de novo.
    v.post("/api/atividades", {"tipo": "NOTA", "titulo": "Liguei", "oportunidadeId": op, "concluida": True})
    sql(conta, "update oportunidades set atualizado_em = :d where id = :i", d=seis, i=op)
    card = v.get("/api/oportunidades/quadro").json()[2]["oportunidades"][0]
    assert card["esfriando"] is False and card["diasSemAtividade"] == 0


def test_campo_personalizado_obrigatorio_na_etapa(conta):
    sup = conta.suporte()
    campo = sup.post("/api/campos", {"entidade": "OPORTUNIDADE", "nome": "Contrato assinado", "tipo": "SIM_NAO"})
    assert campo.status_code in (200, 201), campo.text
    cid = str(campo.json()["id"])
    qualificacao = etapas(conta)[1]
    assert conta.put(f"/api/funil/etapas/{qualificacao}/regras", {"camposObrigatorios": [f"c{cid}"]}).status_code == 200
    op = nova_op(conta, "Com campo", extras={cid: False})
    r = conta.post(f"/api/oportunidades/{op}/etapa", {"etapaId": qualificacao})
    assert r.status_code == 422 and "Contrato assinado" in r.json()["erro"]
    r = conta.put(f"/api/oportunidades/{op}", {"titulo": "Com campo", "etapaId": qualificacao, "extras": {cid: True}})
    assert r.status_code == 200 and r.json()["extras"] == {cid: True}


def test_motivos_de_perda_da_lista(conta):
    v = conta.novo_usuario("VENDEDOR")
    conta.put("/api/motivos-perda", [{"nome": "Preço alto"}, {"nome": "Concorrente"}])
    op = nova_op(v, "Link", valor=900)
    r = v.post(f"/api/oportunidades/{op}/perder", {"motivo": "Outro qualquer"})
    assert r.status_code == 400 and r.json() == {"erro": "Escolha um motivo da lista."}
    p = v.post(f"/api/oportunidades/{op}/perder", {"motivo": "concorrente", "detalhe": "Fechou com a X"}).json()
    assert p["motivoPerda"] == "Concorrente" and p["detalhePerda"] == "Fechou com a X" and p["status"] == "PERDIDA"
    hoje = dt.date.today()
    rel = conta.get(f"/api/relatorios/vendas?de={hoje - dt.timedelta(days=1)}&ate={hoje}").json()
    assert rel["motivosPerda"][0]["motivo"] == "Concorrente"
    # Integração grava o motivo como veio, sem exigir a lista (chamada de serviço, como no Java).
    from vantia.modulos.oportunidade import servico
    from vantia.nucleo import acesso
    from vantia.nucleo.db import transacao

    outra = nova_op(conta, "Importada")
    t = acesso._usuario.set(acesso.UsuarioLogado(id=conta.usuario_id, empresa_id=conta.empresa_id, papel="ADMIN", nome="x", email="x"))
    try:
        with transacao(conta.empresa_id):
            assert servico.perder_importada(outra, "Veio do outro CRM")["motivoPerda"] == "Veio do outro CRM"
    finally:
        acesso._usuario.reset(t)


def test_automacoes_disparam_pelos_ganchos_da_oportunidade(conta):
    pytest.importorskip("vantia.modulos.automacao.rotas")
    pre, vend = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    _, qualificacao, proposta, _ = etapas(conta)
    # Entrou em Qualificação → passa para o vendedor. Preencheu o valor → move para Proposta.
    for regra in ({"tipo": "ENTROU_ETAPA", "etapaId": qualificacao, "acao": "RESPONSAVEL", "usuarioId": vend.id},
                  {"tipo": "CAMPO_PREENCHIDO", "campo": "valor", "acao": "ETAPA", "etapaDestinoId": proposta}):
        r = conta.post("/api/automacoes", regra)
        if r.status_code == 404:
            pytest.skip("módulo de automações fora desta rodada (VANTIA_SO_MODULOS)")
        assert r.status_code in (200, 201), r.text

    org = organizacao(conta, "Hotel Azul")
    pessoa = contato(conta, "Marina Souza", org, email="marina@hotelazul.com")
    op = nova_op(pre, "Link", organizacaoId=org, contatoId=pessoa)
    pre.post(f"/api/oportunidades/{op}/etapa", {"etapaId": qualificacao})
    d = conta.get(f"/api/oportunidades/{op}").json()
    assert d["oportunidade"]["responsavel"]["id"] == vend.id
    assert "Automação passou" in str(d["historico"])
    # O vendedor preenche o valor: vai sozinha para Proposta.
    vend.put(f"/api/oportunidades/{op}", {"titulo": "Link", "valor": 3000, "organizacaoId": org, "contatoId": pessoa})
    assert vend.get(f"/api/oportunidades/{op}").json()["oportunidade"]["etapa"]["id"] == proposta


def test_prioridades_do_dia(conta):
    v, outro = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    calma = nova_op(v, "Calma", valor=100)
    urgente = nova_op(v, "Urgente", valor=50000, previsaoFechamento=str(dt.date.today() - dt.timedelta(days=2)),
                      etapaId=etapas(conta)[3])
    v.post("/api/atividades", {"tipo": "TAREFA", "titulo": "Ligar", "oportunidadeId": calma,
                               "prazo": (dt.datetime.now() + dt.timedelta(days=2)).replace(microsecond=0).isoformat()})
    sql(conta, "update oportunidades set criado_em = :d where id in (:a, :b)",
        d=dt.datetime.now() - dt.timedelta(days=10), a=calma, b=urgente)
    nova_op(outro, "Do outro", valor=999999)

    lista = v.get("/api/oportunidades/prioridades").json()
    assert [p["oportunidade"]["id"] for p in lista] == [urgente, calma]
    # 75% x 0,25 + 20 (maior valor) + 20 (vencida) + 15 (sem tarefa) = 73,75
    assert lista[0]["pontos"] == 74
    assert lista[0]["motivos"] == ["Valor alto", "Previsão de fechamento vencida", "Sem próxima tarefa agendada"]
    assert lista[1]["motivos"] == [] and lista[1]["oportunidade"]["tarefasPendentes"] == 1
    # Gestão vê a equipe toda.
    assert len(conta.get("/api/oportunidades/prioridades").json()) == 3
    assert len(conta.get(f"/api/oportunidades/prioridades?responsavelId={outro.id}").json()) == 1
