"""Auditoria de segurança de 07/12/2026: permissões DENTRO da empresa, tempo real e configuração.

Cada teste aqui falhava antes da correção (o id do achado está no nome ou na primeira linha):
- R-03: vendedor editava cliente e contato dos outros;
- R-05 / N-13: gestor com time via e lançava contratos e faturamento de clientes de fora do time;
- R-07 / N-12: a busca entregava CNPJ e telefone de lead alheio, e a fila sem responsável;
- R-04: evento sem responsável chegava a todos pelo WebSocket;
- R-27: WebSocket aberto continuava recebendo depois de desativar o usuário / suspender a conta;
- N-11, R-14: segredos de exemplo aceitos; documentação da API aberta.
(N-21, venda com desconto pendente, está em test_previsao_e_aprovacao.py; R-15, tabelas de plataforma,
em test_banco_isolado.py.)
"""
from __future__ import annotations

import datetime as dt
import threading

import pytest
from sqlalchemy import text

from apoio_clientes import criado, rel
from vantia.nucleo.acesso import UsuarioLogado
from vantia.nucleo.db import SISTEMA, transacao

SO_QUEM_CUIDA = {"erro": "Só o responsável pelo cliente ou o gestor dele altera este cadastro."}


def _mes_passado() -> str:
    return (dt.date.today().replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")


def _sem_responsavel(conta, cliente_id: int) -> None:
    """Pela tela a gestão sempre fica como responsável; cliente sem responsável vem de integração/importação."""
    with transacao(conta.empresa_id) as s:
        s.execute(text("update organizacoes set responsavel_id = null where id = :i"), {"i": cliente_id})


# ---------------------------------------------------------------- R-03: cliente e contato dos outros


def test_r03_vendedor_ve_mas_nao_altera_cliente_de_outro(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    cli = criado(conta.post("/api/organizacoes", {
        "nome": "Cliente do V2", "responsavelId": v2.id, "documento": "98.765.432/0001-00", "telefone": "(11) 3333-4444",
        "observacoes": "OBS INTERNA"}))
    contato = criado(v2.post("/api/contatos", {"nome": "Pessoa do V2", "organizacaoId": cli, "email": "p@v2.com"}))
    outro_cli = criado(conta.post("/api/organizacoes", {"nome": "Cliente do V1", "responsavelId": v1.id}))

    # A ficha continua visível (base comum), e diz que ele só pode olhar.
    ficha = v1.get(f"/api/organizacoes/{cli}")
    assert ficha.status_code == 200 and ficha.json()["organizacao"]["documento"] == "98765432000100"
    assert (ficha.json()["podeEditar"], ficha.json()["podeExcluir"], ficha.json()["podeEditarPosVenda"]) == (False, False, False)
    assert v1.get(f"/api/contatos/{contato}").json()["podeEditar"] is False
    assert v2.get(f"/api/organizacoes/{cli}").json()["podeEditar"] is True
    assert conta.get(f"/api/organizacoes/{cli}").json()["podeExcluir"] is True

    # Nada de escrita no cliente alheio: cadastro, contatos, relacionamento, pós-venda, matriz.
    for r in (v1.put(f"/api/organizacoes/{cli}", {"nome": "HACK", "situacao": "INATIVO"}),
              v1.put(f"/api/organizacoes/{cli}/matriz", {"matrizId": outro_cli})):
        assert r.status_code == 403 and r.json() == SO_QUEM_CUIDA
    assert v1.put(f"/api/contatos/{contato}", {"nome": "HACK"}).status_code == 403
    assert v1.post("/api/contatos", {"nome": "Intruso", "organizacaoId": cli}).status_code == 403
    assert v1.post(f"/api/organizacoes/{cli}/relacionamentos", rel("Telefone", "liguei")).status_code == 403
    assert v1.put(f"/api/organizacoes/{cli}/pos-venda", {"farol": "Verde"}).status_code == 403
    # Trazer o contato do colega para o próprio cliente também é mexer nele.
    assert v1.put(f"/api/contatos/{contato}", {"nome": "Pessoa do V2", "organizacaoId": outro_cli}).status_code == 403
    depois = conta.get(f"/api/organizacoes/{cli}").json()
    assert depois["organizacao"]["nome"] == "Cliente do V2" and depois["organizacao"]["situacao"] == "PROSPECT"
    assert [c["nome"] for c in depois["contatos"]] == ["Pessoa do V2"] and depois["relacionamentos"] == []

    # O responsável edita; e mandar só o nome NÃO apaga mais o resto do cadastro.
    r = v2.put(f"/api/organizacoes/{cli}", {"nome": "Cliente do V2 LTDA"})
    assert r.status_code == 200, r.text
    assert (r.json()["documento"], r.json()["telefone"], r.json()["observacoes"]) == ("98765432000100", "(11) 3333-4444", "OBS INTERNA")
    assert v2.put(f"/api/organizacoes/{cli}", {"nome": "Cliente do V2 LTDA", "telefone": ""}).json()["telefone"] is None
    # "Quem mudou o quê" registra as mudanças do cadastro (a gestão vê).
    campos = [(a["campo"], a["antes"], a["depois"]) for a in conta.get(f"/api/organizacoes/{cli}").json()["alteracoes"]]
    assert ("nome", "Cliente do V2", "Cliente do V2 LTDA") in campos and ("telefone", "(11) 3333-4444", None) in campos

    # Cliente SEM responsável: qualquer pessoa da empresa cuida.
    _sem_responsavel(conta, cli)
    assert v1.get(f"/api/organizacoes/{cli}").json()["podeEditar"] is True
    assert v1.put(f"/api/organizacoes/{cli}", {"nome": "Cliente sem dono"}).status_code == 200
    assert v1.post("/api/contatos", {"nome": "Novo contato", "organizacaoId": cli}).status_code == 201
    assert v1.post(f"/api/organizacoes/{cli}/relacionamentos", rel("Telefone", "liguei")).status_code == 201


def test_r03_contato_sem_empresa_segue_o_responsavel_do_contato(conta):
    v1, v2 = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    avulso = criado(v2.post("/api/contatos", {"nome": "Avulso do V2", "celular": "(11) 90000-0000"}))
    assert v1.get(f"/api/contatos/{avulso}").status_code == 200  # todos veem
    assert v1.put(f"/api/contatos/{avulso}", {"nome": "HACK"}).status_code == 403
    assert v2.put(f"/api/contatos/{avulso}", {"nome": "Avulso"}).json()["celular"] == "(11) 90000-0000"
    assert conta.put(f"/api/contatos/{avulso}", {"nome": "Avulso (gestão)"}).status_code == 200


# ---------------------------------------------------------------- R-05 / N-13: gestor com time


def test_r05_gestor_com_time_so_mexe_e_ve_valores_dos_clientes_do_time(conta):
    gestor, v1, v2 = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    do_time = criado(conta.post("/api/organizacoes", {"nome": "Time cliente A", "responsavelId": v1.id}))
    de_fora = criado(conta.post("/api/organizacoes", {"nome": "Time cliente B", "responsavelId": v2.id}))
    mes = _mes_passado()
    contratos = {}
    for cli in (do_time, de_fora):
        contratos[cli] = criado(conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Link", "valorMensal": 1000}))
        assert conta.put(f"/api/organizacoes/{cli}/faturamento", {"mes": mes, "valor": 900}).status_code == 200

    def carteira(quem) -> dict:
        return {i["id"]: (i["contratosAtivos"], i["valorMensalContratos"], i["faturamentoUltimoMes"])
                for i in quem.get("/api/organizacoes?q=Time cliente").json()["itens"]}

    # Gestor SEM time continua vendo tudo (como o administrador).
    assert gestor.get(f"/api/organizacoes/{de_fora}/contratos").json()["podeVer"] is True
    assert carteira(gestor) == {do_time: (1, 1000, 900), de_fora: (1, 1000, 900)}

    # Com time (gestor + v1): o cliente do v2 fica de fora, como os leads e as oportunidades dele.
    assert conta.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id}).status_code == 200
    assert gestor.get(f"/api/organizacoes/{de_fora}/contratos").json() == {"podeVer": False, "podeEditar": False, "itens": [], "totais": None}
    fat = gestor.get(f"/api/organizacoes/{de_fora}/faturamento").json()
    assert (fat["podeVer"], fat["podeEditar"], fat["meses"]) == (False, False, [])
    assert gestor.post(f"/api/organizacoes/{de_fora}/contratos", {"produto": "Invasão"}).status_code == 403
    assert gestor.put(f"/api/contratos/{contratos[de_fora]}", {"produto": "Invasão"}).status_code == 404
    assert gestor.put(f"/api/organizacoes/{de_fora}/faturamento", {"mes": mes, "valor": 1}).status_code == 403
    assert gestor.put(f"/api/organizacoes/{de_fora}/pos-venda", {"farol": "Verde"}).status_code == 403
    assert gestor.put(f"/api/organizacoes/{de_fora}", {"nome": "Invasão"}).status_code == 403
    assert gestor.post(f"/api/organizacoes/{de_fora}/relacionamentos", rel("Telefone", "x")).status_code == 403
    assert gestor.delete(f"/api/organizacoes/{de_fora}").status_code == 403
    assert gestor.post(f"/api/organizacoes/{do_time}/mesclar", {"duplicadoId": de_fora}).status_code == 403
    ficha = gestor.get(f"/api/organizacoes/{de_fora}").json()  # a ficha em si continua visível (base comum)
    assert (ficha["podeEditar"], ficha["podeExcluir"], ficha["podeEditarPosVenda"]) == (False, False, False)
    # Na Carteira, os valores do cliente de fora do time não aparecem; e o relatório só soma o time.
    assert carteira(gestor) == {do_time: (1, 1000, 900), de_fora: (None, None, None)}
    assert gestor.get(f"/api/faturamento/resumo?mes={mes}").json()["total"] == 900

    # No cliente do time, o gestor continua mexendo em tudo.
    assert gestor.get(f"/api/organizacoes/{do_time}/contratos").json()["podeEditar"] is True
    assert gestor.post(f"/api/organizacoes/{do_time}/contratos", {"produto": "Wi-Fi"}).status_code == 201
    assert gestor.put(f"/api/organizacoes/{do_time}/faturamento", {"mes": mes, "valor": 950}).status_code == 200
    assert gestor.put(f"/api/organizacoes/{do_time}/pos-venda", {"farol": "Verde"}).status_code == 200
    assert gestor.put(f"/api/organizacoes/{do_time}", {"nome": "Time cliente A LTDA"}).status_code == 200
    # Administrador não tem time: tudo.
    assert carteira(conta) == {do_time: (2, 1000, 950), de_fora: (1, 1000, 900)}
    assert conta.put(f"/api/organizacoes/{de_fora}/faturamento", {"mes": mes, "valor": 901}).status_code == 200


# ---------------------------------------------------------------- R-07 / N-12: busca global


def test_r07_busca_mostra_que_o_lead_existe_sem_entregar_os_dados(conta):
    gestor, v1, v2 = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    lead = criado(v2.post("/api/leads", {"razaoSocial": "Zeta Buscada", "cnpj": "12.345.678/0001-99", "telefone": "(11) 99999-0000",
                                          "email": "dono@zeta.com", "contatoNome": "Dona Zeta"}))
    na_fila = criado(conta.post("/api/leads", {"razaoSocial": "Zeta Fila", "telefone": "(11) 98888-0000", "responsavelId": None}))

    # Por nome, por telefone ou por CNPJ: o vendedor fica sabendo que existe e de quem é. Só isso.
    for q in ("Zeta", "99999-0000", "12345678000199", "dono@zeta.com"):
        achados = v1.get("/api/crm/busca", params={"q": q}).json()["leads"]
        assert [a["id"] for a in achados] == [lead], q  # a fila (sem responsável) não aparece para vendedor
        a = achados[0]
        assert a == {"id": lead, "razaoSocial": "Zeta Buscada", "status": "NOVO", "responsavel": {"id": v2.id, "nome": a["responsavel"]["nome"]},
                     "cnpj": None, "contatoNome": None, "telefone": None, "podeAbrir": False}, q
        assert "dono@zeta.com" not in str(achados) and "99999" not in str(achados)
    assert v1.get(f"/api/leads/{lead}").status_code == 404

    # O dono e a gestão continuam vendo tudo; a fila é só da gestão.
    dele = v2.get("/api/crm/busca?q=Zeta").json()["leads"]
    assert len(dele) == 1 and dele[0]["cnpj"] == "12345678000199" and dele[0]["telefone"] == "(11) 99999-0000"
    assert {a["id"]: a["podeAbrir"] for a in conta.get("/api/crm/busca?q=Zeta").json()["leads"]} == {lead: True, na_fila: True}

    # Gestor com time: o lead de fora do time também sai reduzido; a fila ele vê (é da gestão).
    assert conta.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id}).status_code == 200
    do_gestor = {a["id"]: a for a in gestor.get("/api/crm/busca?q=Zeta").json()["leads"]}
    assert do_gestor[lead]["podeAbrir"] is False and do_gestor[lead]["telefone"] is None and do_gestor[lead]["cnpj"] is None
    assert do_gestor[na_fila]["podeAbrir"] is True and do_gestor[na_fila]["telefone"] == "(11) 98888-0000"


# ---------------------------------------------------------------- R-04: quem recebe cada evento em tempo real


def _conexao(papel: str, id_: int = 7, equipe: list[int] | None = None, integracao: bool = False):
    from vantia.tempo_real import Conexao

    return Conexao(ws=None, usuario=UsuarioLogado(id=id_, empresa_id=1, papel=papel, nome="x", email="x@x", equipe=equipe,
                                                 integracao=integracao), token="t")


def _ev(tipo: str, responsavel_id: int | None = None, usuarios: list[int] | None = None) -> dict:
    return {"tipo": tipo, "responsavel_id": responsavel_id, "usuarios": usuarios, "empresa_id": 1}


def test_r04_evento_sem_responsavel_so_vai_para_a_gestao():
    vendedor, admin = _conexao("VENDEDOR"), _conexao("ADMIN", 2)
    gestor_sem_time, gestor_com_time = _conexao("GESTOR", 8), _conexao("GESTOR", 8, equipe=[8, 7])
    chave = _conexao("ADMIN", 1, integracao=True)

    # Dado sensível sem dono (cliente sem responsável, usuários da conta, teste, pedido de loja).
    for tipo in ("contrato.criado", "contrato.atualizado", "faturamento.lancado", "usuario.criado", "usuario.atualizado",
                 "teste.ping", "pedido.recebido", "relacionamento.contato_registrado", "oportunidade.criada", "evento.novo.qualquer"):
        e = _ev(tipo)
        assert not vendedor.pode_receber(e), tipo
        assert not gestor_com_time.pode_receber(e), tipo
        assert gestor_sem_time.pode_receber(e) and admin.pode_receber(e) and chave.pode_receber(e), tipo

    # Com responsável: o dono, a gestão dele e mais ninguém.
    for tipo in ("contrato.criado", "faturamento.lancado", "oportunidade.ganha", "lead.criado", "relacionamento.contato_registrado"):
        assert vendedor.pode_receber(_ev(tipo, 7)) and not vendedor.pode_receber(_ev(tipo, 99)), tipo
        assert gestor_com_time.pode_receber(_ev(tipo, 7)) and not gestor_com_time.pode_receber(_ev(tipo, 99)), tipo
        assert gestor_sem_time.pode_receber(_ev(tipo, 99)) and admin.pode_receber(_ev(tipo, 99)), tipo

    # As exceções seguem a API: clientes e contatos são base comum; a fila de leads é de todo gestor;
    # conversa de cliente sem dono aparece para quem atende.
    for tipo in ("organizacao.criada", "organizacao.atualizada", "contato.atualizado"):
        assert vendedor.pode_receber(_ev(tipo)) and vendedor.pode_receber(_ev(tipo, 99)), tipo
    assert not vendedor.pode_receber(_ev("lead.criado")) and gestor_com_time.pode_receber(_ev("lead.criado"))
    assert vendedor.pode_receber(_ev("mensagem.recebida")) and not vendedor.pode_receber(_ev("mensagem.recebida", 99))

    # Evento pessoal: só os donos, e nunca a integração.
    assert vendedor.pode_receber(_ev("chat.mensagem", usuarios=[7])) and not admin.pode_receber(_ev("chat.mensagem", usuarios=[7]))
    assert not chave.pode_receber(_ev("notificacao.criada", usuarios=[1]))
    # O filtro pedido pelo cliente continua valendo.
    admin.padroes = ["lead.*"]
    assert admin.pode_receber(_ev("lead.criado")) and not admin.pode_receber(_ev("contrato.criado"))


def test_r04_modulos_publicam_o_dono_do_evento(conta):
    """Contrato e faturamento de cliente SEM responsável saem sem dono (só a gestão recebe); os eventos
    do cliente levam o responsável."""
    v = conta.novo_usuario("VENDEDOR")
    cli = criado(conta.post("/api/organizacoes", {"nome": "Cliente dos eventos", "responsavelId": v.id}))
    conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Link", "valorMensal": 10})
    _sem_responsavel(conta, cli)
    conta.post(f"/api/organizacoes/{cli}/contratos", {"produto": "Outro", "valorMensal": 20})
    conta.put(f"/api/organizacoes/{cli}/faturamento", {"mes": _mes_passado(), "valor": 5})
    with transacao(conta.empresa_id) as s:
        linhas = [tuple(l) for l in s.execute(text(
            "select tipo, responsavel_id from eventos where tipo in ('contrato.criado', 'faturamento.lancado', 'organizacao.criada') "
            "order by id"))]
    assert linhas == [("organizacao.criada", v.id), ("contrato.criado", v.id), ("contrato.criado", None), ("faturamento.lancado", None)]


# ---------------------------------------------------------------- R-27: a sessão cai, o WebSocket cai junto


def _esperar(ws, segundos: float = 15) -> dict:
    """Próxima mensagem do WebSocket, sem deixar o teste pendurado se ela nunca vier."""
    caixa: dict = {}

    def ler():
        try:
            caixa["msg"] = ws.receive_json()
        except Exception as e:  # noqa: BLE001
            caixa["erro"] = e

    t = threading.Thread(target=ler, daemon=True)
    t.start()
    t.join(segundos)
    assert not t.is_alive(), "o servidor não mandou nada: o WebSocket continuou aberto"
    if "erro" in caixa:
        raise caixa["erro"]
    return caixa["msg"]


def _entrar(cliente, token: str):
    ws = cliente.websocket_connect("/ws")
    ws.__enter__()
    ws.send_json({"tipo": "entrar", "token": token})
    assert ws.receive_json()["tipo"] == "pronto"
    return ws


def _fechou_com_4401(ws) -> None:
    from starlette.websockets import WebSocketDisconnect

    assert _esperar(ws) == {"tipo": "erro", "erro": "Sessão encerrada. Entre de novo."}
    with pytest.raises(WebSocketDisconnect) as e:
        _esperar(ws)
    assert e.value.code == 4401


def test_r27_websocket_cai_quando_o_usuario_e_desativado(conta):
    v = conta.novo_usuario("VENDEDOR")
    ws, ws_admin = _entrar(conta.c, v.token), _entrar(conta.c, conta.token)
    try:
        assert conta.put(f"/api/usuarios/{v.id}", {"ativo": False}).status_code == 200
        _fechou_com_4401(ws)  # na hora (o banco avisa), não em 5 minutos
        # O administrador da mesma empresa continua conectado e recebendo.
        ws_admin.send_json({"tipo": "ping"})
        assert _esperar(ws_admin) == {"tipo": "pong"}
    finally:
        ws.close()  # o servidor ja fechou; isto solta a tarefa do lado do teste
        ws_admin.close()


def test_r27_websocket_cai_quando_a_conta_e_suspensa(conta, nova_conta):
    outra = nova_conta()
    ws, ws_outra = _entrar(conta.c, conta.token), _entrar(conta.c, outra.token)
    try:
        with transacao(SISTEMA) as s:  # o que o Console faz ao suspender
            s.execute(text("update empresas set ativa = false, bloqueio_motivo = 'teste' where id = :i"), {"i": conta.empresa_id})
        _fechou_com_4401(ws)
        ws_outra.send_json({"tipo": "ping"})  # a outra empresa nem percebe
        assert _esperar(ws_outra) == {"tipo": "pong"}
    finally:
        ws.close()
        ws_outra.close()
        with transacao(SISTEMA) as s:
            s.execute(text("update empresas set ativa = true, bloqueio_motivo = null where id = :i"), {"i": conta.empresa_id})


def test_n27_limite_de_conexoes_por_pessoa(conta, monkeypatch):
    from starlette.websockets import WebSocketDisconnect

    from vantia import tempo_real

    monkeypatch.setattr(tempo_real, "MAX_POR_USUARIO", 2)
    abertas = [_entrar(conta.c, conta.token), _entrar(conta.c, conta.token)]
    try:
        ws = conta.c.websocket_connect("/ws")
        ws.__enter__()
        ws.send_json({"tipo": "entrar", "token": conta.token})
        assert "Conexões demais" in ws.receive_json()["erro"]
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
        assert e.value.code == 4429
    finally:
        for a in abertas:
            a.close()


# ---------------------------------------------------------------- N-11 / R-14: configuração


def test_n11_segredo_de_exemplo_ou_fraco_e_recusado():
    from vantia.config import _exigir_segredo, _exigir_senha_do_banco

    for ruim in ("troque-por-um-segredo-aleatorio-com-pelo-menos-32-caracteres",  # o do .env.example antigo
                 "TROQUE-por-outro-segredo-aleatorio-00000000000000",              # variação do exemplo
                 "a" * 40, "abababababababababababababababababab",                 # repetido
                 "curto-demais"):
        with pytest.raises(RuntimeError):
            _exigir_segredo("VANTIA_JWT_SECRET", ruim, 32)
    _exigir_segredo("VANTIA_JWT_SECRET", "kQ3v9ZxT7mB2nL5pR8sW1yD4fG6hJ0aCeUiOqXzVbNm", 32)
    for ruim in ("troque-esta-senha", "troque-esta-outra-senha", "vantia", "vantia_app", "senha", "curta123"):
        with pytest.raises(RuntimeError):
            _exigir_senha_do_banco("VANTIA_DB_SENHA", ruim)
    _exigir_senha_do_banco("VANTIA_DB_SENHA", "f3a9c1e7b5d2486a")


def test_r14_documentacao_fechada_e_saude_sem_detalhes(cliente):
    # Sem VANTIA_DOCS=1 o mapa das rotas não é publicado.
    assert cliente.get("/api/docs").status_code == 404
    assert cliente.get("/api/openapi.json").status_code == 404
    r = cliente.get("/api/saude")
    assert r.status_code == 200 and r.json() == {"status": "UP"}
    assert r.headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"


def test_n04_migracao_exige_a_senha_do_dono(monkeypatch):
    """A API e o trabalhador sobem sem a senha do dono; só quem migra precisa dela (e avisa quando falta)."""
    from vantia import config as cfg

    sem_dono = cfg.config().model_copy(update={"db_url_admin": ""})
    monkeypatch.setattr(cfg, "config", lambda: sem_dono)
    with pytest.raises(RuntimeError, match="VANTIA_DB_ADMIN_SENHA"):
        cfg.url_do_dono()
