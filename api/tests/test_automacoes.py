"""Automações: cadastro, gatilhos de evento (ganha, etapa, campo), regras por tempo e a rotina de
hora em hora. (Porte do AutomacoesTest, mais as ações de responsável, etapa e mensagem.)"""
import datetime as dt

from sqlalchemy import text

from apoio_integracoes import contar, eventos, precisa_de, tarefas
from vantia.modelos import Lead, ModeloMensagem, ModeloMensagemCanal, Organizacao, OrganizacaoSituacao
from vantia.modulos.automacao import servico
from vantia.nucleo.db import como_sistema, transacao


def _envelhecer(tabela: str, id_: int, dias: int) -> None:
    with como_sistema() as s:
        s.execute(text(f"update {tabela} set atualizado_em = :a where id = :i"),
                  {"a": dt.datetime.now() - dt.timedelta(days=dias), "i": id_})


def _lead(conta, dono_id: int, razao: str, dias_parado: int = 0) -> int:
    with transacao(conta.empresa_id) as s:
        x = Lead(razao_social=razao, responsavel_id=dono_id, telefone="11 3333-4444")
        s.add(x)
        s.flush()
        id_ = x.id
    if dias_parado:
        _envelhecer("leads", id_, dias_parado)
    return id_


def _atividades(usuario_id: int) -> list[dict]:
    with como_sistema() as s:
        return [dict(r) for r in s.execute(text(
            "select tipo, titulo, descricao, prazo, concluida, criado_por_id, oportunidade_id, organizacao_id, contato_id "
            "from atividades where responsavel_id = :u order by id"), {"u": usuario_id}).mappings()]


# ---------------------------------------------------------------- cadastro


def test_cadastro_valida_e_respeita_papel_e_empresa(nova_conta):
    a = nova_conta("A")
    v, g = a.novo_usuario("VENDEDOR"), a.novo_usuario("GESTOR")
    assert v.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": "x"}).status_code == 403
    assert a.post("/api/automacoes", {"titulo": "x"}).json() == {"erro": "Escolha o tipo."}
    assert a.post("/api/automacoes", {"tipo": "INVENTADO", "titulo": "x"}).json() == {"erro": "Dados inválidos."}
    r = a.post("/api/automacoes", {"tipo": "OPORTUNIDADE_PARADA", "titulo": "x"})
    assert r.status_code == 400 and r.json() == {"erro": "Informe depois de quantos dias parado."}
    assert a.post("/api/automacoes", {"tipo": "LEAD_PARADO", "titulo": "x", "dias": 0}).json() == {"erro": "Dias de 1 a 365."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": "x", "prazoDias": 91}).json() == {"erro": "Prazo de 0 a 90 dias."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": "t" * 161}).json() == {"erro": "Título muito longo."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": " "}).json() == {"erro": "Dê um título para a tarefa."}
    assert a.post("/api/automacoes", {"tipo": "ENTROU_ETAPA", "titulo": "x"}).json() == {"erro": "Escolha a etapa."}
    assert a.post("/api/automacoes", {"tipo": "CAMPO_PREENCHIDO", "titulo": "x", "campo": "nada"}).json() == {"erro": "Escolha o campo."}
    assert a.post("/api/automacoes", {"tipo": "LEAD_PARADO", "dias": 3, "acao": "RESPONSAVEL", "usuarioId": v.id}).json() == {
        "erro": "Esta ação não vale para este gatilho."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "acao": "ETAPA"}).json() == {"erro": "Esta ação não vale para este gatilho."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "acao": "RESPONSAVEL"}).json() == {
        "erro": "Escolha o novo responsável (usuário ativo)."}
    assert a.post("/api/automacoes", {"tipo": "CAMPO_PREENCHIDO", "campo": "valor", "acao": "ETAPA"}).json() == {
        "erro": "Escolha a etapa de destino."}
    assert a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "acao": "MENSAGEM", "modeloId": 999999}).json() == {
        "erro": "Escolha o modelo de mensagem."}

    etapas = a.get("/api/funil/etapas").json()
    r = g.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": " Implantação: {cliente} ", "prazoDias": 2, "dias": 9,
                                   "etapaId": etapas[0]["id"], "campo": "valor", "usuarioId": v.id})
    assert r.status_code == 201
    # Só fica o que vale para o gatilho e a ação escolhidos.
    assert r.json() == {"id": r.json()["id"], "tipo": "VENDA_GANHA", "acao": "TAREFA", "ativo": True, "dias": None, "prazoDias": 2,
                        "etapaId": None, "campo": None, "usuarioId": None, "etapaDestinoId": None, "modeloId": None,
                        "titulo": "Implantação: {cliente}"}
    id_ = r.json()["id"]
    resp = a.post("/api/automacoes", {"tipo": "CAMPO_PREENCHIDO", "campo": "valor", "acao": "RESPONSAVEL", "usuarioId": v.id}).json()
    assert resp["titulo"].startswith("Passar para ") and resp["usuarioId"] == v.id and resp["campo"] == "valor"
    mover = a.post("/api/automacoes", {"tipo": "CAMPO_PREENCHIDO", "campo": "produto", "acao": "ETAPA",
                                       "etapaDestinoId": etapas[1]["id"]}).json()
    assert mover["titulo"] == f"Mover para {etapas[1]['nome']}" and mover["etapaDestinoId"] == etapas[1]["id"]
    a.post("/api/automacoes", {"tipo": "LEAD_PARADO", "titulo": "Retomar lead {lead}", "dias": 3})
    # Ordenadas pelo tipo (nome) e depois pela ordem de criação.
    assert [x["tipo"] for x in v.get("/api/automacoes").json()] == ["CAMPO_PREENCHIDO", "CAMPO_PREENCHIDO", "LEAD_PARADO", "VENDA_GANHA"]

    assert a.put(f"/api/automacoes/{id_}", {"tipo": "LEAD_PARADO", "titulo": "x", "dias": 2}).json() == {
        "erro": "O tipo da automação não muda. Crie outra."}
    assert v.put(f"/api/automacoes/{id_}", {"tipo": "VENDA_GANHA", "titulo": "x"}).status_code == 403
    r = a.put(f"/api/automacoes/{id_}", {"tipo": "VENDA_GANHA", "titulo": "Boas-vindas", "ativo": False})
    assert r.status_code == 200 and (r.json()["titulo"], r.json()["ativo"], r.json()["prazoDias"]) == ("Boas-vindas", False, 0)

    # Outra empresa não enxerga, não altera, não exclui nem roda as regras da A.
    b = nova_conta("B")
    assert b.get("/api/automacoes").json() == []
    assert b.put(f"/api/automacoes/{id_}", {"tipo": "VENDA_GANHA", "titulo": "x"}).status_code == 404
    assert b.delete(f"/api/automacoes/{id_}").json() == {"erro": "Automação não encontrado."}
    assert v.delete(f"/api/automacoes/{id_}").status_code == 403
    assert a.delete(f"/api/automacoes/{id_}").status_code == 204
    assert len(a.get("/api/automacoes").json()) == 3


# ---------------------------------------------------------------- por tempo


def test_regras_por_tempo_criam_tarefa_uma_vez_por_situacao(nova_conta):
    a = nova_conta("A")
    v = a.novo_usuario("VENDEDOR")
    assert v.post("/api/automacoes/rodar").status_code == 403
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 0}
    a.post("/api/automacoes", {"tipo": "LEAD_PARADO", "titulo": "Retomar lead {lead}", "dias": 3, "prazoDias": 1})
    a.post("/api/automacoes", {"tipo": "FORA_PERIODICIDADE", "titulo": "Falar com {cliente}"})
    lead = _lead(a, v.id, "Mercado Lua")
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 0}, "só depois de 3 dias sem atualização"
    _envelhecer("leads", lead, 5)
    with transacao(a.empresa_id) as s:
        s.add(Organizacao(nome="Cliente Mensal", responsavel_id=v.id, situacao=OrganizacaoSituacao.CLIENTE, periodicidade="Mensal",
                          ultimo_contato=dt.date.today() - dt.timedelta(days=40)))
        s.add(Organizacao(nome="Cliente Em Dia", responsavel_id=v.id, situacao=OrganizacaoSituacao.CLIENTE, periodicidade="Mensal",
                          ultimo_contato=dt.date.today() - dt.timedelta(days=5)))
        s.add(Organizacao(nome="Só Prospect", responsavel_id=v.id, periodicidade="Semanal"))
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 2}
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 0}

    feitas = _atividades(v.id)
    assert [t["titulo"] for t in feitas] == ["Retomar lead Mercado Lua", "Falar com Cliente Mensal"]
    do_lead = feitas[0]
    assert do_lead["tipo"] == "TAREFA" and do_lead["concluida"] is False and do_lead["criado_por_id"] == v.id
    assert do_lead["descricao"] == "Lead parado há 3+ dias: Mercado Lua · 11 3333-4444\nCriada automaticamente pela automação."
    assert do_lead["prazo"] == dt.datetime.combine(dt.date.today() + dt.timedelta(days=1), dt.time(9, 0))
    assert feitas[1]["prazo"] == dt.datetime.combine(dt.date.today(), dt.time(18, 0)), "prazo 0 = hoje às 18h"
    assert feitas[1]["descricao"] == "Criada automaticamente pela automação." and feitas[1]["organizacao_id"] is not None
    assert [e["titulo"] for e in eventos(a.empresa_id, "atividade.criada")] == [t["titulo"] for t in feitas]

    # Lead mexido e parado de novo é outra situação: nova tarefa.
    _envelhecer("leads", lead, 4)
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 1}
    # Responsável desativado não recebe tarefa.
    _lead(a, v.id, "Outro lead", dias_parado=10)
    a.put(f"/api/usuarios/{v.id}", {"ativo": False})
    assert a.post("/api/automacoes/rodar").json() == {"criadas": 0}


def test_rotina_roda_todas_as_empresas_e_uma_falha_nao_derruba_as_outras(nova_conta, monkeypatch):
    a, b = nova_conta("A"), nova_conta("B")
    for c in (a, b):
        c.post("/api/automacoes", {"tipo": "LEAD_PARADO", "titulo": "Retomar {lead}", "dias": 2})
        _lead(c, c.usuario_id, f"Lead da {c.empresa}", dias_parado=3)
    original = servico.varrer

    def varrer():
        from vantia.nucleo.db import empresa_atual

        if empresa_atual() == a.empresa_id:
            raise RuntimeError("empresa com problema")
        return original()

    monkeypatch.setattr(servico, "varrer", varrer)
    servico.rodar_todas()
    assert (tarefas(a.usuario_id), tarefas(b.usuario_id)) == (0, 1)
    monkeypatch.setattr(servico, "varrer", original)
    servico.rodar_todas()
    servico.rodar_todas()
    assert (tarefas(a.usuario_id), tarefas(b.usuario_id)) == (1, 1)
    # Cada tarefa ficou na empresa certa.
    assert contar("select count(*) from atividades where empresa_id = :e and responsavel_id = :u", e=a.empresa_id, u=b.usuario_id) == 0
    assert contar("select count(*) from atividades where empresa_id = :e and titulo = 'Retomar Lead da B'", e=b.empresa_id) == 1


# ---------------------------------------------------------------- gatilhos de evento (pela API de oportunidades)


def test_automacoes_criam_tarefa_uma_vez_so(cliente, nova_conta):
    precisa_de(cliente, "/api/oportunidades", "/api/organizacoes", "/api/leads")
    a = nova_conta("A")
    v = a.novo_usuario("VENDEDOR")
    a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "titulo": "Implantação: {cliente}", "prazoDias": 2})
    a.post("/api/automacoes", {"tipo": "LEAD_PARADO", "titulo": "Retomar lead {lead}", "dias": 3})
    assert len(v.get("/api/automacoes").json()) == 2

    antes = tarefas(v.id)
    cli = v.post("/api/organizacoes", {"nome": "Padaria Sol"}).json()["id"]
    op = v.post("/api/oportunidades", {"titulo": "Link", "organizacaoId": cli}).json()["id"]
    v.post(f"/api/oportunidades/{op}/ganhar")
    assert tarefas(v.id) == antes + 1
    assert "Implantação: Padaria Sol" in str(v.get(f"/api/oportunidades/{op}").json()["atividades"])
    # Reabrir e ganhar de novo não duplica.
    v.post(f"/api/oportunidades/{op}/reabrir")
    v.post(f"/api/oportunidades/{op}/ganhar")
    assert tarefas(v.id) == antes + 1

    # Lead parado: só depois de 3 dias sem atualização, e uma vez por situação.
    lead = v.post("/api/leads", {"razaoSocial": "Mercado Lua"}).json()["id"]
    assert a.post("/api/automacoes/rodar").json()["criadas"] == 0
    _envelhecer("leads", lead, 5)
    assert a.post("/api/automacoes/rodar").json()["criadas"] == 1
    assert a.post("/api/automacoes/rodar").json()["criadas"] == 0
    assert tarefas(v.id) == antes + 2

    # Outra empresa não enxerga nem roda as regras da A.
    b = nova_conta("B")
    assert b.get("/api/automacoes").json() == []
    assert b.post("/api/automacoes/rodar").json()["criadas"] == 0

    # O sino do vendedor mostra o lead novo.
    sino = v.get("/api/notificacoes").json()
    assert sino["leadsNovos"] == 1
    assert "Mercado Lua" in str(sino["itens"])


def test_entrou_na_etapa_campo_preenchido_responsavel_etapa_e_mensagem(cliente, conta):
    precisa_de(cliente, "/api/oportunidades", "/api/contatos", "/api/organizacoes")
    a = conta
    v, pos = a.novo_usuario("VENDEDOR", "Vera Vendas"), a.novo_usuario("VENDEDOR", "Paulo Pós")
    etapas = a.get("/api/funil/etapas").json()
    e1, e2, e3 = etapas[0], etapas[1], etapas[2]
    with transacao(a.empresa_id) as s:
        m = ModeloMensagem(canal=ModeloMensagemCanal.EMAIL, nome="Boas-vindas", assunto="Olá {primeiro_nome}",
                           corpo="Oi {nome}, aqui é {vendedor} da {minha_empresa}. Parabéns, {empresa}!")
        s.add(m)
        s.flush()
        modelo = m.id

    # Preencheu o produto -> vai para a 2ª etapa; entrou na 2ª -> tarefa de follow-up; entrou na 3ª -> nada.
    a.post("/api/automacoes", {"tipo": "CAMPO_PREENCHIDO", "campo": "produto", "acao": "ETAPA", "etapaDestinoId": e2["id"]})
    a.post("/api/automacoes", {"tipo": "ENTROU_ETAPA", "etapaId": e2["id"], "titulo": "Follow-up {oportunidade}"})
    # Ganhou -> passa para o pós-venda, e a mensagem pronta já sai para ele (troca de responsável vem antes).
    a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "acao": "MENSAGEM", "modeloId": modelo, "prazoDias": 1})
    a.post("/api/automacoes", {"tipo": "VENDA_GANHA", "acao": "RESPONSAVEL", "usuarioId": pos.id})

    org = v.post("/api/organizacoes", {"nome": "Padaria Sol"}).json()["id"]
    contato = v.post("/api/contatos", {"nome": "Joana Lima", "email": "joana@sol.com", "organizacaoId": org}).json()["id"]
    op = v.post("/api/oportunidades", {"titulo": "Link", "organizacaoId": org, "contatoId": contato}).json()
    assert op["etapa"]["id"] == e1["id"] and tarefas(v.id) == 0
    r = v.put(f"/api/oportunidades/{op['id']}", {"titulo": "Link", "organizacaoId": org, "contatoId": contato, "produto": "Fibra"})
    assert r.status_code == 200
    d = v.get(f"/api/oportunidades/{op['id']}").json()
    assert d["oportunidade"]["etapa"]["id"] == e2["id"]
    assert f'Automação moveu de "{e1["nome"]}" para "{e2["nome"]}".' in str(d["historico"])
    assert [t["titulo"] for t in _atividades(v.id)] == ["Follow-up Link"]
    assert contar("select count(*) from oportunidade_eventos where oportunidade_id = :o and tipo = 'AVANCOU'", o=op["id"]) == 1
    assert [e["etapaId"] for e in eventos(a.empresa_id, "oportunidade.etapa_mudou") if e.get("automacao")] == [e2["id"]]
    # Mover à mão para outra etapa e voltar não repete a tarefa.
    v.post(f"/api/oportunidades/{op['id']}/etapa", {"etapaId": e3["id"]})
    v.post(f"/api/oportunidades/{op['id']}/etapa", {"etapaId": e2["id"]})
    assert tarefas(v.id) == 1

    assert v.post(f"/api/oportunidades/{op['id']}/ganhar").status_code == 200
    d = a.get(f"/api/oportunidades/{op['id']}").json()
    assert d["oportunidade"]["responsavel"]["id"] == pos.id
    assert "Automação passou de Vera Vendas para Paulo Pós." in str(d["historico"])
    msg = _atividades(pos.id)
    assert len(msg) == 1 and msg[0]["tipo"] == "EMAIL" and msg[0]["titulo"] == "Enviar e-mail: Olá Joana"
    assert msg[0]["descricao"] == (f"Para: joana@sol.com\nAssunto: Olá Joana\n\nOi Joana Lima, aqui é Paulo Pós da {a.empresa}. "
                                   'Parabéns, Padaria Sol!\n\nMensagem pronta criada pela automação (modelo "Boas-vindas").')
    assert msg[0]["prazo"] == dt.datetime.combine(dt.date.today() + dt.timedelta(days=1), dt.time(9, 0))
    assert (msg[0]["oportunidade_id"], msg[0]["organizacao_id"], msg[0]["contato_id"]) == (op["id"], org, contato)
    assert tarefas(v.id) == 1
