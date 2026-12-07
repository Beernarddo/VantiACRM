"""Chat interno: 1 a 1, lido/não lido, grupos, sino e isolamento entre empresas."""
from sqlalchemy import text

from vantia.nucleo.db import como_sistema


def _item(lista, pessoa_id):
    return next((p for p in lista["pessoas"] if p["pessoa"]["id"] == pessoa_id), None)


def _eventos(empresa_id, tipo):
    with como_sistema() as s:
        return list(s.execute(text("select dados, usuarios, responsavel_id from eventos where empresa_id = :e and tipo = :t order by id"),
                              {"e": empresa_id, "t": tipo}).mappings())


def test_conversa_um_a_um_e_grupos(conta, nova_conta):
    a = conta
    admin_id = a.usuario_id
    v = a.novo_usuario("VENDEDOR", "VENDEDOR Vera")
    g = a.novo_usuario("GESTOR")

    # Vendedor fala com o admin.
    assert v.post(f"/api/chat/pessoa/{admin_id}", {"texto": "  "}).status_code == 400
    assert v.post(f"/api/chat/pessoa/{v.id}", {"texto": "eu mesmo"}).status_code == 404
    r = v.post(f"/api/chat/pessoa/{admin_id}", {"texto": "Chefe, posso dar 15% na Padaria?"})
    assert r.status_code == 201 and r.json()["deId"] == v.id and r.json()["lida"] is False
    la = a.get("/api/chat").json()
    do_v = _item(la, v.id)
    assert do_v["naoLidas"] == 1
    assert "15%" in do_v["ultima"]["texto"] and do_v["ultima"]["minha"] is False
    assert do_v["pessoa"]["online"] is True  # acabou de usar o chat
    assert f"#/conversas/pessoa/{v.id}" in a.get("/api/notificacoes").text
    # Tempo real: evento pessoal só para os dois, e o aviso para quem recebeu.
    ev = _eventos(a.empresa_id, "chat.mensagem")
    assert sorted(ev[-1]["usuarios"]) == sorted([v.id, admin_id]) and ev[-1]["dados"]["paraId"] == admin_id
    aviso = _eventos(a.empresa_id, "notificacao.criada")[-1]
    assert aviso["usuarios"] == [admin_id] and aviso["dados"]["link"] == f"#/conversas/pessoa/{v.id}"

    # Admin abre: marca como lida; vendedor vê o "lida".
    conv = a.get(f"/api/chat/pessoa/{v.id}").json()
    assert len(conv["mensagens"]) == 1
    assert _item(a.get("/api/chat").json(), v.id)["naoLidas"] == 0
    assert _item(v.get("/api/chat").json(), admin_id)["ultima"]["lida"] is True
    resp = a.post(f"/api/chat/pessoa/{v.id}", {"texto": "Pode, até 15%."}).json()

    # Só apaga a própria mensagem.
    assert v.delete(f"/api/chat/mensagens/{resp['id']}").status_code == 404
    assert a.delete(f"/api/chat/mensagens/{resp['id']}").status_code == 200
    depois = v.get(f"/api/chat/pessoa/{admin_id}").json()["mensagens"]
    assert depois[1]["apagada"] is True
    assert depois[1]["texto"] == ""

    # Grupo: vendedor cria com o gestor; admin não é membro e não vê.
    assert v.post("/api/chat/grupos", {"nome": "Sem gente", "membros": []}).status_code == 400
    assert v.post("/api/chat/grupos", {"nome": " ", "membros": [g.id]}).json()["erro"] == "Dê um nome ao grupo."
    r = v.post("/api/chat/grupos", {"nome": "Time Sul", "membros": [g.id]})
    assert r.status_code == 201
    grupo = r.json()["id"]
    assert v.post(f"/api/chat/grupo/{grupo}", {"texto": "Bom dia, time!"}).status_code == 201
    assert sorted(_eventos(a.empresa_id, "chat.mensagem")[-1]["usuarios"]) == sorted([v.id, g.id])
    lg = g.get("/api/chat").json()["grupos"]
    assert len(lg) == 1
    assert lg[0]["naoLidas"] == 1
    assert lg[0]["membros"] == 2
    assert lg[0]["ultima"]["deNome"].startswith("VENDEDOR")
    assert f"#/conversas/grupo/{grupo}" in g.get("/api/notificacoes").text
    assert a.get("/api/chat").json()["grupos"] == []
    assert a.get(f"/api/chat/grupo/{grupo}").status_code == 404
    assert a.post(f"/api/chat/grupo/{grupo}", {"texto": "oi"}).status_code == 404
    cg = g.get(f"/api/chat/grupo/{grupo}").json()
    assert cg["mensagens"][0]["deNome"].startswith("VENDEDOR")
    assert cg["podeEditar"] is False and cg["criadoPorId"] == v.id and len(cg["membros"]) == 2
    assert g.get("/api/chat").json()["grupos"][0]["naoLidas"] == 0
    # Gestor não edita grupo dos outros; quem criou edita.
    assert g.put(f"/api/chat/grupos/{grupo}", {"nome": "X", "membros": []}).status_code == 403
    assert v.put(f"/api/chat/grupos/{grupo}", {"nome": "Time Sul e Norte", "membros": [g.id, admin_id]}).status_code == 200
    assert a.get(f"/api/chat/grupo/{grupo}").json()["nome"] == "Time Sul e Norte"
    assert g.post(f"/api/chat/grupos/{grupo}/sair").status_code == 200
    assert g.get("/api/chat").json()["grupos"] == []

    # Outra empresa não alcança ninguém daqui.
    b = nova_conta()
    assert b.post(f"/api/chat/pessoa/{v.id}", {"texto": "oi"}).status_code == 404
    assert b.get(f"/api/chat/pessoa/{v.id}").status_code == 404
    assert b.get(f"/api/chat/grupo/{grupo}").status_code == 404
    assert b.put(f"/api/chat/grupos/{grupo}", {"nome": "X", "membros": []}).status_code == 404
    assert b.delete(f"/api/chat/mensagens/{resp['id']}").status_code == 404
    assert b.post("/api/chat/grupos", {"nome": "X", "membros": [v.id]}).status_code == 400
    assert b.get("/api/chat").json()["pessoas"] == []
