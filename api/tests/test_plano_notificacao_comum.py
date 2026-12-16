"""Planos (módulos liberados, trava de rota, cache), sino de avisos e as peças comuns
(e-mail simulado, QR code, extras e referências)."""
import datetime as dt
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import text

from vantia.modelos import Atividade, AtividadeTipo, Contato, Lead, Oportunidade, OportunidadeAprovacao, Organizacao
from vantia.modulos.comum import email as correio
from vantia.modulos.comum import qrcode, referencias
from vantia.modulos.comum.extras import extras_ler
from vantia.modulos.plano import rotas as trava_de_plano
from vantia.modulos.plano import servico as planos
from vantia.modulos.plano.servico import Modulo, PlanoReq
from vantia.nucleo import acesso, seguranca
from vantia.nucleo.acesso import UsuarioLogado
from vantia.nucleo.comum import agora
from vantia.nucleo.db import como_sistema, transacao
from vantia.nucleo.erros import NegocioException

# ---------------------------------------------------------------- planos


def test_modulo_exigido_por_cada_rota():
    assert Modulo.da_rota("/api/leads") is Modulo.LEADS
    assert Modulo.da_rota("/api/leads/12") is Modulo.LEADS
    assert Modulo.da_rota("/api/oportunidades/5/itens") is Modulo.PROPOSTAS
    assert Modulo.da_rota("/api/oportunidades/5/aprovacao") is Modulo.PROPOSTAS
    assert Modulo.da_rota("/api/oportunidades/5") is None
    assert Modulo.da_rota("/api/mensagens/estado") is None
    assert Modulo.da_rota("/api/mensagens") is Modulo.WHATSAPP
    assert Modulo.da_rota("/api/relatorios/inspecao") is Modulo.PREVISAO
    assert Modulo.da_rota("/api/relatorios/vendas") is Modulo.RELATORIOS
    assert Modulo.da_rota("/api/integracao/v1/leads") is Modulo.INTEGRACOES
    assert Modulo.da_rota("/api/eu") is None
    assert Modulo.da_chave("lojas") is Modulo.LOJAS and Modulo.da_chave("inventado") is None
    assert [m.chave for m in Modulo] == ["leads", "whatsapp", "lojas", "previsao", "automacoes", "propostas", "metas", "integracoes",
                                           "relacionamento", "agenda", "relatorios", "chat", "bi"]


def _plano(nome: str) -> int:
    return next(p["id"] for p in planos.planos() if p["nome"] == nome)


def test_rota_de_modulo_fora_do_plano_responde_403(cliente, conta):
    # Chave de API gravada direto no banco (o módulo de chaves é de outra leva).
    segredo = "vtk_" + seguranca.aleatorio(24)
    with como_sistema() as s:
        s.execute(text("insert into chaves_api (empresa_id, nome, prefixo, hash, criado_por_id, criado_em) "
                       "values (:e, 'Teste', :p, :h, :u, :a)"),
                  {"e": conta.empresa_id, "p": segredo[:12], "h": seguranca.sha256_hex(segredo), "u": conta.usuario_id, "a": agora()})
    h = {"X-Api-Key": segredo}
    assert cliente.get("/api/integracao/v1/eventos", headers=h).status_code == 200

    planos.definir_conta(conta.empresa_id, _plano("Essencial"), None, None)
    bloq = cliente.get("/api/integracao/v1/eventos", headers=h)
    assert bloq.status_code == 403
    assert bloq.json() == {"erro": "O plano da sua empresa não inclui API e planilhas. Fale com a Vantia Tech para liberar."}
    # A base continua liberada, e o módulo avulso libera na hora.
    assert conta.get("/api/funil/etapas").status_code == 200
    planos.definir_conta(conta.empresa_id, _plano("Essencial"), ["integracoes"], None)
    assert cliente.get("/api/integracao/v1/eventos", headers=h).status_code == 200


def test_trava_usa_o_plano_da_conta(conta):
    u = UsuarioLogado(id=conta.usuario_id, empresa_id=conta.empresa_id, papel="ADMIN", nome="x", email="x")
    trava_de_plano.trava("/api/leads", u)  # plano Completo: passa
    planos.definir_conta(conta.empresa_id, _plano("Profissional"), None, None)
    trava_de_plano.trava("/api/leads", u)
    trava_de_plano.trava("/api/atividades", u)
    with pytest.raises(NegocioException) as e:
        trava_de_plano.trava("/api/lojas", u)
    assert e.value.status == 403 and "Lojas virtuais" in e.value.mensagem and "Vantia" in e.value.mensagem


def test_liberado_tem_cache_e_esquecer(conta):
    lib = planos.liberado(conta.empresa_id)
    assert lib.plano == "Completo" and lib.max_usuarios is None and lib.tem(Modulo.LOJAS) and lib.teste_ate is not None
    assert list(lib.modulos) == sorted(m.chave for m in Modulo)
    # Mudança por fora (sem avisar o cache) só aparece depois de esquecer.
    with como_sistema() as s:
        s.execute(text("update empresas set max_usuarios = 7, modulos_extras = 'leads' where id = :i"), {"i": conta.empresa_id})
    assert planos.liberado(conta.empresa_id).max_usuarios is None
    planos.esquecer(conta.empresa_id)
    lib = planos.liberado(conta.empresa_id)
    assert lib.max_usuarios == 7 and lib.extras == ("leads",)
    assert planos.liberado(999999999) == planos.Liberado(None, None, (), (), None, None)
    planos.esquecer(None)


def test_planos_do_console(conta):
    nome = f"Lojista {uuid.uuid4().hex[:8]}"
    novo = planos.criar(PlanoReq(nome=f" {nome} ", modulos=["whatsapp", "lojas", "lojas"], max_usuarios=4, preco_mensal="199.999"))
    p = next(x for x in planos.planos() if x["id"] == novo)
    assert p == {"id": novo, "nome": nome, "descricao": None, "modulos": ["whatsapp", "lojas"], "maxUsuarios": 4,
                 "ativo": True, "contas": 0, "precoMensal": Decimal("200.00")}
    for req, status, msg in [(PlanoReq(nome=nome), 409, "Já existe um plano com esse nome."),
                             (PlanoReq(nome=" "), 400, "Dê um nome ao plano."),
                             (PlanoReq(nome="x" * 61), 400, "Nome muito longo."),
                             (PlanoReq(nome="Outro", modulos=["inventado"]), 400, "Módulo desconhecido: inventado"),
                             (PlanoReq(nome="Outro", max_usuarios=0), 400, "Limite de usuários inválido."),
                             (PlanoReq(nome="Outro", preco_mensal=-1), 400, "Preço inválido.")]:
        with pytest.raises(NegocioException) as e:
            planos.criar(req)
        assert (e.value.status, e.value.mensagem) == (status, msg)

    planos.definir_conta(conta.empresa_id, novo, None, None)
    assert conta.get("/api/eu").json()["empresa"]["modulos"] == ["lojas", "whatsapp"]
    assert next(x for x in planos.planos() if x["id"] == novo)["contas"] == 1
    # Alterar o plano vale na hora para as contas dele.
    planos.atualizar(novo, PlanoReq(nome=nome, modulos=["metas"], max_usuarios=None, ativo=False))
    empresa = conta.get("/api/eu").json()["empresa"]
    assert empresa["modulos"] == ["metas"] and empresa["maxUsuarios"] is None
    with pytest.raises(NegocioException) as e:
        planos.atualizar(999999999, PlanoReq(nome="Nada"))
    assert e.value.status == 404
    for args in [(conta.empresa_id, 999999999, None, None), (999999999, novo, None, None)]:
        with pytest.raises(NegocioException) as e:
            planos.definir_conta(*args)
        assert e.value.status == 404
    with pytest.raises(NegocioException) as e:
        planos.definir_conta(conta.empresa_id, novo, ["inventado"], None)
    assert e.value.status == 400
    assert planos.plano_padrao() == _plano("Essencial")


def test_preco_dos_modulos_avulsos():
    planos.definir_preco_modulo("lojas", "49.9")
    assert planos.precos_modulos()["lojas"] == Decimal("49.90")
    planos.definir_preco_modulo("lojas", None)
    assert "lojas" not in planos.precos_modulos()
    with pytest.raises(NegocioException):
        planos.definir_preco_modulo("inventado", 10)


# ---------------------------------------------------------------- sino de avisos


def test_sino_mostra_o_que_e_meu_e_pede_acao(conta):
    v, outro = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    vazio = v.get("/api/notificacoes").json()
    assert vazio == {"total": 0, "atrasadas": 0, "hoje": 0, "leadsNovos": 0, "foraPeriodicidade": 0, "itens": [], "aprovacoes": 0}

    etapa = conta.get("/api/funil/etapas").json()[0]["id"]
    agora_ = agora()
    # Perto da meia-noite não sobra "hoje": o teste só cobra o aviso de hoje quando ele cabe no dia.
    cabe_hoje = agora_.hour < 23
    with transacao(conta.empresa_id) as s:
        org = Organizacao(nome="Hotel Azul")
        s.add(org)
        s.flush()

        def atividade(titulo, prazo, dono, **kw):
            s.add(Atividade(tipo=AtividadeTipo.TAREFA, titulo=titulo, prazo=prazo, responsavel_id=dono, criado_por_id=dono, **kw))

        atividade("Ligar para o hotel", agora_ - dt.timedelta(days=2), v.id, organizacao_id=org.id)
        atividade("Já feita", agora_ - dt.timedelta(days=1), v.id, concluida=True)
        atividade("Do outro", agora_ - dt.timedelta(days=1), outro.id)
        if cabe_hoje:
            atividade("Mandar proposta", agora_ + dt.timedelta(minutes=30), v.id)
        s.add(Lead(razao_social="Padaria Sol", interesse="Link 1GB", responsavel_id=v.id))
        s.add(Lead(razao_social="Lead do outro", responsavel_id=outro.id))
        s.add(Oportunidade(titulo="Link dedicado", etapa_id=etapa, responsavel_id=v.id,
                           aprovacao_status=OportunidadeAprovacao.PENDENTE, aprovacao_desconto=Decimal("12.50")))
        s.add(Oportunidade(titulo="Recusada", etapa_id=etapa, responsavel_id=v.id, aprovacao_status=OportunidadeAprovacao.RECUSADA,
                           aprovacao_obs="Margem baixa", aprovacao_em=agora_))

    sino = v.get("/api/notificacoes").json()
    assert sino["atrasadas"] == 1 and sino["leadsNovos"] == 1 and sino["aprovacoes"] == 1 and sino["foraPeriodicidade"] == 0
    assert sino["hoje"] == (1 if cabe_hoje else 0) and sino["total"] == 3 + sino["hoje"]
    por_tipo = {i["tipo"]: i for i in sino["itens"]}
    assert set(por_tipo["ATRASADA"]) == {"chave", "tipo", "titulo", "detalhe", "link", "quando"}
    assert por_tipo["ATRASADA"]["titulo"] == "Ligar para o hotel" and por_tipo["ATRASADA"]["detalhe"] == "Atrasada · Hotel Azul"
    assert por_tipo["ATRASADA"]["link"] == "#/agenda/atrasadas" and por_tipo["ATRASADA"]["chave"].endswith("-atr")
    assert por_tipo["LEAD_NOVO"]["titulo"] == "Padaria Sol" and por_tipo["LEAD_NOVO"]["detalhe"] == "Lead novo aguardando contato · Link 1GB"
    # O vendedor vê o desconto recusado; a aprovação pendente é aviso da gestão. As aprovações vêm na frente.
    assert por_tipo["APROVACAO"]["detalhe"] == "Desconto recusado: Margem baixa" and sino["itens"][0]["tipo"] == "APROVACAO"
    if cabe_hoje:
        assert por_tipo["HOJE"]["detalhe"].startswith("Hoje às ") and por_tipo["HOJE"]["detalhe"].endswith(" · Tarefa")

    do_admin = conta.get("/api/notificacoes").json()
    assert do_admin["total"] == 1 and do_admin["aprovacoes"] == 1
    assert do_admin["itens"][0]["detalhe"].startswith("Desconto de 12,5% aguardando aprovação · ")
    assert do_admin["itens"][0]["link"].startswith("#/oportunidade/")


def test_sino_de_outra_empresa_fica_vazio(nova_conta):
    a, b = nova_conta(), nova_conta()
    with transacao(a.empresa_id) as s:
        s.add(Lead(razao_social="Lead da A", responsavel_id=a.usuario_id))
    assert a.get("/api/notificacoes").json()["leadsNovos"] == 1
    assert b.get("/api/notificacoes").json()["total"] == 0


# ---------------------------------------------------------------- peças comuns


def test_email_sem_smtp_e_simulado():
    para = f"alguem-{uuid.uuid4()}@teste.com"
    assert not correio.plataforma_configurada()
    assert correio.enviar(correio.Email(para, "Assunto", "Texto", None, "Vantia CRM")) == correio.SIMULADO
    ultimo = correio.simulados()[0]
    assert ultimo.email.para == para and ultimo.email.texto == "Texto" and ultimo.em is not None
    for i in range(60):
        correio.enviar(correio.Email(f"{i}@teste.com", "x", "y"))
    assert len(correio.simulados()) == 50
    # SMTP próprio que não responde: erro legível, sem derrubar com exceção crua.
    with pytest.raises(NegocioException) as e:
        correio.enviar(correio.Email(para, "x", "y"), correio.Smtp("127.0.0.1", 9, None, None, "a@b.com", True))
    # A mensagem é fixa: o texto que o servidor (ou a rede) devolveu não volta para a tela.
    assert e.value.status == 502 and e.value.mensagem == correio.ERRO_CONEXAO


def test_qrcode_em_svg():
    uri = seguranca.totp_uri(seguranca.totp_novo_segredo(), "ana@teste.com", "Vantia CRM")
    svg = qrcode.svg(uri)
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ') and svg.endswith("</svg>")
    assert 'shape-rendering="crispEdges"' in svg and "h1v1h-1z" in svg
    # Margem de 2 módulos: o primeiro ponto preto é o canto do marcador, na coluna 2 da linha 2.
    assert 'd="M2 2h1v1h-1z' in svg


def test_extras_ler():
    assert extras_ler('{"3":"x","4":1.5}') == {"3": "x", "4": 1.5}
    assert extras_ler(None) == {} and extras_ler("  ") == {} and extras_ler("[1]") == {} and extras_ler("{x") == {}


def test_referencias_so_acham_dentro_da_empresa_e_do_escopo(nova_conta):
    a, b = nova_conta(), nova_conta()
    gestor, v1, fora = a.novo_usuario("GESTOR"), a.novo_usuario("VENDEDOR"), a.novo_usuario("VENDEDOR")
    a.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id})
    a.put(f"/api/usuarios/{fora.id}", {"ativo": False})
    etapa_a = a.get("/api/funil/etapas").json()[0]["id"]
    etapa_b = b.get("/api/funil/etapas").json()[0]["id"]
    with transacao(b.empresa_id) as s:
        org_b, contato_b = Organizacao(nome="Org da B"), Contato(nome="Contato da B")
        s.add_all([org_b, contato_b])
    with transacao(a.empresa_id) as s:
        org_a, contato_a = Organizacao(nome="Org da A"), Contato(nome="Contato da A")
        s.add_all([org_a, contato_a])

    def como(usuario_id, papel, equipe=None):
        return acesso._usuario.set(UsuarioLogado(id=usuario_id, empresa_id=a.empresa_id, papel=papel, nome="x", email="x", equipe=equipe))

    def erro(fn, *args) -> str:
        with pytest.raises(NegocioException) as e:
            fn(*args)
        assert e.value.status == 400
        return e.value.mensagem

    with transacao(a.empresa_id):
        t = como(a.usuario_id, "ADMIN")
        try:
            assert referencias.eu_usuario().id == a.usuario_id
            assert referencias.responsavel(None).id == a.usuario_id
            assert referencias.responsavel(v1.id).id == v1.id
            assert erro(referencias.responsavel, b.usuario_id) == "Responsável não encontrado."
            assert erro(referencias.responsavel, fora.id) == "O responsável escolhido está desativado."
            assert referencias.organizacao(None) is None and referencias.contato(None) is None
            assert referencias.organizacao(org_a.id).nome == "Org da A" and referencias.contato(contato_a.id).nome == "Contato da A"
            assert erro(referencias.organizacao, org_b.id) == "Empresa não encontrada."
            assert erro(referencias.contato, contato_b.id) == "Contato não encontrado."
            assert referencias.etapa(etapa_a).id == etapa_a
            assert erro(referencias.etapa, etapa_b) == "Etapa não encontrada."
            assert erro(referencias.etapa, None) == "Escolha a etapa do funil."
        finally:
            acesso._usuario.reset(t)
        # Gestor com time só escolhe gente do time; vendedor é sempre o próprio responsável.
        t = como(gestor.id, "GESTOR", [v1.id, gestor.id])
        try:
            assert referencias.responsavel(v1.id).id == v1.id
            assert erro(referencias.responsavel, a.usuario_id) == "Escolha alguém da sua equipe como responsável."
        finally:
            acesso._usuario.reset(t)
        t = como(v1.id, "VENDEDOR")
        try:
            assert referencias.responsavel(a.usuario_id).id == v1.id
        finally:
            acesso._usuario.reset(t)


def test_telas_que_dependem_do_plano(conta):
    """Relacionamento, Agenda, Relatórios e Chat são módulos: no Essencial as rotas deles recusam e a
    base (clientes, tarefas da oportunidade, visão geral) continua funcionando."""
    assert Modulo.da_rota("/api/contratos/3") is Modulo.RELACIONAMENTO and Modulo.da_rota("/api/faturamento/resumo") is Modulo.RELACIONAMENTO
    assert Modulo.da_rota("/api/atividades/calendario") is Modulo.AGENDA and Modulo.da_rota("/api/atividades") is None
    assert Modulo.da_rota("/api/relatorios/vendas") is Modulo.RELATORIOS and Modulo.da_rota("/api/chat/grupos") is Modulo.CHAT
    assert Modulo.da_rota("/api/organizacoes/1") is None and Modulo.da_rota("/api/visao-geral") is None
    hoje = dt.date.today().isoformat()
    travadas = ("/api/chat", "/api/faturamento/resumo", f"/api/relatorios/vendas?de={hoje}&ate={hoje}",
                f"/api/atividades/calendario?de={hoje}&ate={hoje}")
    for rota in travadas:  # plano Completo: tudo abre
        assert conta.get(rota).status_code == 200, rota
    eu = conta.get("/api/eu").json()["empresa"]
    assert {"relacionamento", "agenda", "relatorios", "chat"} <= set(eu["modulos"]) and eu["usuariosAtivos"] == 1

    planos.definir_conta(conta.empresa_id, _plano("Essencial"), None, None)
    try:
        for rota in travadas:
            r = conta.get(rota)
            assert r.status_code == 403 and "O plano da sua empresa não inclui" in r.json()["erro"], rota
        for rota in ("/api/organizacoes", "/api/atividades?filtro=hoje", "/api/visao-geral", "/api/funil/etapas"):
            assert conta.get(rota).status_code == 200, rota
        eu = conta.get("/api/eu").json()["empresa"]
        assert eu["modulos"] == ["propostas"] and eu["maxUsuarios"] == 3
        # Avulso: liga só a agenda.
        planos.definir_conta(conta.empresa_id, _plano("Essencial"), ["agenda"], None)
        assert conta.get(travadas[3]).status_code == 200 and conta.get("/api/chat").status_code == 403
    finally:
        planos.definir_conta(conta.empresa_id, _plano("Completo"), None, None)
