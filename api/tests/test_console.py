"""Console Vantia: login separado do CRM, planos/módulos/limite de usuários, suporte, equipe da Vantia
(porte da parte do Console de ConsoleESegurancaTest) e a carteira: preços e receita, teste grátis
(aviso, fim, reabrir, converter), saúde/implantação e histórico (porte de CarteiraTest)."""
import datetime as dt
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import text

from apoio_console import OPERADOR, SENHA_OPERADOR, Operador, console, entrar_no_console
from conftest import SENHA, Pessoa
from vantia.config import config
from vantia.modelos import Organizacao
from vantia.modulos.comum import email as correio
from vantia.modulos.console import servico
from vantia.modulos.console.contas import reais
from vantia.modulos.plano import rotas as trava_de_plano
from vantia.modulos.plano import servico as planos
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import UsuarioLogado
from vantia.nucleo.comum import agora, hoje
from vantia.nucleo.db import como_sistema, transacao
from vantia.nucleo.erros import NegocioException

# As rotas do ConsoleController (os @*Mapping do Java), para conferir que nenhuma ficou de fora.
ROTAS_JAVA = {
    ("POST", "/api/console/publico/entrar"), ("POST", "/api/console/publico/codigo"), ("POST", "/api/console/publico/configurar-2fa"),
    ("GET", "/api/console/eu"), ("PUT", "/api/console/eu/senha"),
    ("GET", "/api/console/painel"), ("GET", "/api/console/contas"), ("GET", "/api/console/contas/{id}/historico"),
    ("PUT", "/api/console/contas/{id}/teste"), ("POST", "/api/console/contas/{id}/converter"), ("GET", "/api/console/contas/{id}"),
    ("POST", "/api/console/contas"), ("PUT", "/api/console/contas/{id}"), ("PUT", "/api/console/contas/{id}/suspensao"),
    ("POST", "/api/console/contas/{id}/suporte"),
    ("GET", "/api/console/modulos"), ("PUT", "/api/console/modulos/{chave}/preco"), ("GET", "/api/console/segmentos"),
    ("GET", "/api/console/planos"), ("POST", "/api/console/planos"), ("PUT", "/api/console/planos/{id}"),
    ("GET", "/api/console/operadores"), ("POST", "/api/console/operadores"), ("PUT", "/api/console/operadores/{id}/ativo"),
    ("POST", "/api/console/operadores/{id}/zerar-2fa"),
    # Depois da auditoria de segurança (não vieram do Java): senha provisória de operador e auditoria do Console.
    ("POST", "/api/console/operadores/{id}/redefinir-senha"),
    ("GET", "/api/console/auditoria"), ("GET", "/api/console/auditoria/acoes"),
}


def _tem_rota(cliente, caminho: str) -> bool:
    """Módulo de outra leva pode não estar carregado nesta rodada (VANTIA_SO_MODULOS)."""
    return any(getattr(r, "path", None) == caminho for r in cliente.app.routes)


def _plano(op: Operador, nome: str) -> int:
    return next(p["id"] for p in op.get("/api/console/planos").json() if p["nome"] == nome)


def _novo_plano(op: Operador, preco, mods: list[str]) -> int:
    r = op.post("/api/console/planos", {"nome": f"Plano {uuid.uuid4().hex[:8]}", "modulos": mods, "maxUsuarios": 5, "precoMensal": preco})
    assert r.status_code == 201, r.text
    return r.json()["id"]


class Criada:
    """Conta criada pelo Console: o administrador ainda com a senha provisória."""

    def __init__(self, op: Operador, plano: int, teste_dias: int | None, segmento: str = "SERVICOS"):
        self.op = op
        self.email = f"cli-{uuid.uuid4()}@carteira.com"
        corpo = {"empresa": "Empresa " + self.email[4:10], "segmento": segmento, "planoId": plano, "nome": "Dona Cliente",
                 "email": self.email}
        if teste_dias is not None:
            corpo["testeDias"] = teste_dias
        r = op.post("/api/console/contas", corpo)
        assert r.status_code == 201, r.text
        c = r.json()
        assert set(c) == {"empresaId", "usuarioId", "email", "senhaProvisoria"}
        self.id, self.usuario_id, self.senha = c["empresaId"], c["usuarioId"], c["senhaProvisoria"]

    def conta(self) -> dict:
        r = self.op.get(f"/api/console/contas/{self.id}")
        assert r.status_code == 200, r.text
        return r.json()

    def historico(self) -> str:
        return self.op.get(f"/api/console/contas/{self.id}/historico").text

    def entrar(self) -> Pessoa:
        """O administrador do cliente entra e troca a senha provisória."""
        c = self.op.c
        t = c.post("/api/publico/entrar", json={"email": self.email, "senha": self.senha}).json()["token"]
        r = c.put("/api/eu/senha", headers={"Authorization": f"Bearer {t}"}, json={"atual": self.senha, "nova": "senhaNova123"})
        assert r.status_code == 200, r.text
        return Pessoa(c, r.json()["token"], self.usuario_id, self.email)  # a troca encerra a sessão da provisória


def _novo_usuario(admin: Pessoa):
    return admin.post("/api/usuarios", {"nome": "Mais Um", "email": f"q-{uuid.uuid4()}@x.com", "papel": "VENDEDOR"})


# ---------------------------------------------------------------- rotas e login


def test_todas_as_rotas_do_console_java_existem(cliente):
    rotas = {(m, r.path) for r in cliente.app.routes if getattr(r, "path", "").startswith("/api/console")
             for m in r.methods if m != "HEAD"}
    assert rotas == ROTAS_JAVA


def test_console_separado_do_crm(cliente, conta):
    op = console(cliente)
    # Login do Console não abre o CRM, e login de cliente não abre o Console.
    assert cliente.get("/api/eu", headers=op.h).status_code == 401
    assert conta.get("/api/console/contas").status_code == 401
    sem_login = cliente.get("/api/console/contas")
    assert sem_login.status_code == 401 and sem_login.json() == {"erro": "Entre no Console Vantia."}
    errada = cliente.post("/api/console/publico/entrar", json={"email": OPERADOR, "senha": "errada"})
    assert errada.status_code == 401 and errada.json() == {"erro": "E-mail ou senha incorretos."}
    assert cliente.post("/api/console/publico/entrar", json={"email": "ninguem@vantia.tech", "senha": "x"}).status_code == 401
    assert cliente.post("/api/console/publico/entrar", json={}).status_code == 401
    eu = op.get("/api/console/eu").json()
    assert set(eu) == {"id", "nome", "email", "ativo", "doisFatores", "ultimoAcesso", "trocarSenha"}
    assert eu["doisFatores"] is True and eu["email"] == OPERADOR and eu["ultimoAcesso"] is not None and eu["trocarSenha"] is False
    # Conta criada pelo site fica no plano de cadastro (Completo).
    assert conta.get("/api/eu").json()["empresa"]["plano"] == "Completo"


def test_login_em_duas_etapas_do_console(cliente):
    console(cliente)  # garante o operador com o app autenticador já configurado
    e = cliente.post("/api/console/publico/entrar", json={"email": OPERADOR.upper(), "senha": SENHA_OPERADOR}).json()
    assert set(e) == {"token", "desafio", "configurar", "segredo", "qrSvg", "trocarSenha"}
    assert e["token"] is None and e["configurar"] is None and e["segredo"] is None and e["desafio"]
    # O desafio não é sessão, nem do Console nem do CRM, e não serve para "configurar".
    assert cliente.get("/api/console/eu", headers={"Authorization": "Bearer " + e["desafio"]}).status_code == 401
    assert cliente.get("/api/eu", headers={"Authorization": "Bearer " + e["desafio"]}).status_code == 401
    vencido = cliente.post("/api/console/publico/configurar-2fa", json={"desafio": e["desafio"], "codigo": "123456"})
    assert vencido.status_code == 401 and vencido.json() == {"erro": "O tempo acabou. Entre de novo."}
    assert cliente.post("/api/console/publico/codigo", json={"desafio": "lixo", "codigo": "123456"}).status_code == 401
    errado = cliente.post("/api/console/publico/codigo", json={"desafio": e["desafio"], "codigo": "abc"})
    assert errado.status_code == 401 and errado.json() == {"erro": "Código não confere."}


def test_muitas_tentativas_bloqueiam_o_login_do_console(cliente):
    email = f"forca-{uuid.uuid4()}@vantia.tech"
    for _ in range(5):
        assert cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "errada"}).status_code == 401
    r = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "errada"})
    assert r.status_code == 429 and r.json() == {"erro": "Muitas tentativas. Espere 15 minutos."}


def test_sem_exigir_2fa_entra_so_com_a_senha(cliente, monkeypatch):
    op = console(cliente)
    email = f"direto-{uuid.uuid4()}@vantia.tech"
    prov = op.post("/api/console/operadores", {"nome": "Sem Duas Etapas", "email": email}).json()["senhaProvisoria"]
    monkeypatch.setenv("VANTIA_CONSOLE_EXIGIR_2FA", "false")
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    assert e["token"] and e["trocarSenha"] is True and e["desafio"] is None and e["configurar"] is None
    assert cliente.get("/api/console/eu", headers={"Authorization": "Bearer " + e["token"]}).json()["doisFatores"] is False


def test_operadores_iniciais_na_subida(cliente, conta, monkeypatch, caplog):
    """Quem está em VANTIA_PLATAFORMA_ADMINS vira operador uma vez só, SEMPRE com senha provisória e troca
    obrigatória; quem tem login no CRM não leva a senha de lá para o Console (R-30/N-14)."""
    novo = f"inicial-{uuid.uuid4()}@vantia.tech"
    monkeypatch.setattr(config(), "plataforma_admins", f" {conta.email.upper()} , {novo}")
    monkeypatch.setenv("VANTIA_CONSOLE_SENHA_INICIAL", "inicialForte99")
    from vantia.modulos.console import rotas

    rotas.ao_subir()
    rotas.ao_subir()
    with como_sistema() as s:
        linhas = s.execute(text("select nome, email, trocar_senha from operadores where email in (:a, :b) order by email"),
                           {"a": conta.email, "b": novo}).all()
        mesmo_hash = s.execute(text("select count(*) from operadores o join usuarios u on lower(u.email) = lower(o.email) "
                                    "and u.senha_hash = o.senha_hash")).scalar_one()
    assert sorted(linhas) == sorted([(conta.email.split("@")[0], conta.email, True), (novo.split("@")[0], novo, True)])
    assert mesmo_hash == 0
    # A senha do CRM NÃO entra no Console; a senha inicial passa da primeira etapa (pede para configurar o app).
    assert cliente.post("/api/console/publico/entrar", json={"email": conta.email, "senha": SENHA}).status_code == 401
    for email in (conta.email, novo):
        e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "inicialForte99"}).json()
        assert e["configurar"] and e["qrSvg"].startswith("<svg") and e["token"] is None and e["trocarSenha"] is True
    # Sem senha inicial: provisória aleatória, que NÃO vai para o log; quem tem terminal no servidor gera outra.
    monkeypatch.setenv("VANTIA_CONSOLE_SENHA_INICIAL", "")
    outro = f"inicial-{uuid.uuid4()}@vantia.tech"
    monkeypatch.setattr(config(), "plataforma_admins", outro)
    caplog.set_level("INFO")
    servico.criar_iniciais()
    with como_sistema() as s:
        assert s.execute(text("select trocar_senha from operadores where email = :e"), {"e": outro}).scalar_one() is True
    assert "senha provisória aleatória" in caplog.text and "console.terminal senha" in caplog.text
    from vantia.modulos.console import terminal

    senha = terminal.nova_senha(outro)
    assert senha not in caplog.text
    e = cliente.post("/api/console/publico/entrar", json={"email": outro, "senha": senha}).json()
    assert e["configurar"] and e["trocarSenha"] is True


# ---------------------------------------------------------------- planos, módulos e limite de usuários


def test_planos_modulos_e_limite_de_usuarios(cliente):
    op = console(cliente)
    essencial, prof = _plano(op, "Essencial"), _plano(op, "Profissional")
    c = Criada(op, essencial, None, segmento="ECOMMERCE")
    admin = c.entrar()
    empresa = admin.get("/api/eu").json()["empresa"]
    assert empresa["plano"] == "Essencial" and empresa["modulos"] == ["propostas"] and empresa["maxUsuarios"] == 3

    # Bloqueado no servidor, com explicação.
    u = UsuarioLogado(id=c.usuario_id, empresa_id=c.id, papel="ADMIN", nome="x", email="x")
    with pytest.raises(NegocioException) as e:
        trava_de_plano.trava("/api/leads", u)
    assert e.value.status == 403 and "Leads e prospecção" in e.value.mensagem and "Vantia" in e.value.mensagem
    if _tem_rota(cliente, "/api/leads"):
        bloq = admin.get("/api/leads")
        assert bloq.status_code == 403 and "Leads e prospecção" in bloq.json()["erro"]
    if _tem_rota(cliente, "/api/produtos"):
        assert admin.get("/api/produtos").status_code == 200

    # Limite: 3 usuários ativos.
    assert _novo_usuario(admin).status_code == 201
    assert _novo_usuario(admin).status_code == 201
    cheio = _novo_usuario(admin)
    assert cheio.status_code == 409 and "até 3" in cheio.json()["erro"]

    # Console libera leads avulso e aumenta o limite: vale na hora.
    r = op.put(f"/api/console/contas/{c.id}", {"planoId": essencial, "extras": ["leads"], "maxUsuarios": 5, "observacao": "Cortesia"})
    assert r.status_code == 200 and r.content == b""
    trava_de_plano.trava("/api/leads", u)
    if _tem_rota(cliente, "/api/leads"):
        assert admin.get("/api/leads").status_code == 200
    assert _novo_usuario(admin).status_code == 201
    conta = c.conta()
    assert conta["extras"] == ["leads"] and conta["limiteUsuarios"] == 5 and conta["maxUsuarios"] == 5
    assert conta["modulos"] == ["leads", "propostas"] and conta["observacao"] == "Cortesia" and conta["usuarios"] == 4
    invalido = op.put(f"/api/console/contas/{c.id}", {"planoId": prof, "extras": ["inventado"]})
    assert invalido.status_code == 400 and invalido.json() == {"erro": "Módulo desconhecido: inventado"}
    assert c.conta()["plano"] == "Essencial"  # a alteração recusada não deixou nada pela metade

    # Novo plano no Console.
    nome = f"Lojista {uuid.uuid4().hex[:8]}"
    novo = op.post("/api/console/planos", {"nome": nome, "modulos": ["lojas", "whatsapp"], "maxUsuarios": 4})
    assert novo.status_code == 201 and set(novo.json()) == {"id"}
    repetido = op.post("/api/console/planos", {"nome": nome, "modulos": []})
    assert repetido.status_code == 409 and repetido.json() == {"erro": "Já existe um plano com esse nome."}
    assert op.put(f"/api/console/contas/{c.id}", {"planoId": novo.json()["id"]}).status_code == 200
    assert admin.get("/api/eu").json()["empresa"]["modulos"] == ["lojas", "whatsapp"]
    # Editar o plano vale na hora para as contas dele.
    assert op.put(f"/api/console/planos/{novo.json()['id']}", {"nome": nome, "modulos": ["metas"], "ativo": False}).status_code == 200
    assert admin.get("/api/eu").json()["empresa"]["modulos"] == ["metas"]
    assert op.put("/api/console/planos/999999999", {"nome": "Nada"}).status_code == 404
    assert op.put(f"/api/console/contas/{c.id}", {"planoId": 999999999}).status_code == 404


def test_modulos_e_segmentos(cliente):
    op = console(cliente)
    mods = op.get("/api/console/modulos").json()
    assert [m["chave"] for m in mods] == ["leads", "whatsapp", "lojas", "previsao", "automacoes", "propostas", "metas", "integracoes",
                                           "relacionamento", "agenda", "relatorios", "chat", "bi"]
    assert set(mods[0]) == {"chave", "nome", "descricao", "precoMensal"} and mods[0]["nome"] == "Leads e prospecção"
    segs = op.get("/api/console/segmentos").json()
    assert segs == cliente.get("/api/publico/segmentos").json() and set(segs[0]) == {"codigo", "nome", "descricao", "etapas"}
    desconhecido = op.put("/api/console/modulos/inventado/preco", {"precoMensal": 10})
    assert desconhecido.status_code == 400 and desconhecido.json() == {"erro": "Módulo desconhecido: inventado"}


def test_validacao_ao_criar_conta(cliente, conta):
    op = console(cliente)
    base = {"empresa": "Nova", "nome": "Dono", "email": f"dono-{uuid.uuid4()}@nova.com"}
    for corpo, status, msg in [
        ({**base, "empresa": " "}, 400, "Informe empresa, nome e e-mail do administrador."),
        ({**base, "email": "sem-arroba"}, 400, "Informe empresa, nome e e-mail do administrador."),
        ({"empresa": "Nova"}, 400, "Informe empresa, nome e e-mail do administrador."),
        ({**base, "nome": "x" * 121}, 400, "Algum campo está longo demais."),
        ({**base, "testeDias": 91}, 400, "Teste grátis: de 1 a 90 dias."),
        ({**base, "testeDias": -1}, 400, "Teste grátis: de 1 a 90 dias."),
        ({**base, "segmento": "INVENTADO"}, 400, "Tipo de negócio inválido."),
        ({**base, "email": conta.email}, 409, "Este e-mail já tem uma conta. Entre com ele."),
    ]:
        r = op.post("/api/console/contas", corpo)
        assert (r.status_code, r.json()) == (status, {"erro": msg}), corpo
    # Sem plano escolhido entra no plano padrão (Essencial) e, sem dias de teste, já como pagante.
    r = op.post("/api/console/contas", base)
    assert r.status_code == 201
    c = op.get(f"/api/console/contas/{r.json()['empresaId']}").json()
    assert c["plano"] == "Essencial" and c["testeAte"] is None and c["pagoDesde"] == hoje().isoformat()
    assert c["segmento"] == "ASSINATURA" and c["admin"] == "Dono" and c["adminEmail"] == base["email"]
    for url in ("/api/console/contas/999999999", "/api/console/contas/999999999/historico"):
        nada = op.get(url)
        assert nada.status_code == 404 and nada.json() == {"erro": "Conta não encontrado."}
    assert op.put("/api/console/contas/999999999/suspensao", {"suspender": False}).status_code == 404
    assert op.post("/api/console/contas/999999999/suporte").status_code == 404


# ---------------------------------------------------------------- suporte e suspensão


def test_suporte_configura_de_longe(cliente, conta):
    op = console(cliente)
    # O administrador do cliente não mexe na personalização, campos e lojas (a auditoria ele vê).
    ajuste = {"modulosDesligados": ["agenda"]}
    assert conta.put("/api/empresa/personalizacao", ajuste).status_code == 403
    assert conta.get("/api/auditoria").status_code == 200
    if _tem_rota(cliente, "/api/lojas"):
        assert conta.get("/api/lojas").status_code == 403
    # A Vantia entra como suporte e configura.
    s = op.post(f"/api/console/contas/{conta.empresa_id}/suporte")
    assert s.status_code == 200 and set(s.json()) == {"token", "url"}
    assert s.json()["url"] == config().url_publica.rstrip("/") + "/#/suporte/" + s.json()["token"]
    sup = Pessoa(cliente, s.json()["token"], conta.usuario_id, conta.email)
    assert sup.get("/api/eu").json()["suporteVantia"]
    assert sup.put("/api/empresa/personalizacao", ajuste).status_code == 200
    assert "VANTIA_ACESSO" in sup.get("/api/auditoria").text
    # A sessão de suporte não abre o Console.
    assert sup.get("/api/console/contas").status_code == 401

    # Suspender: login mostra o motivo; o suporte ainda entra.
    sem_motivo = op.put(f"/api/console/contas/{conta.empresa_id}/suspensao", {"suspender": True})
    assert sem_motivo.status_code == 400 and sem_motivo.json()["erro"].startswith("Diga o motivo (")
    assert op.put(f"/api/console/contas/{conta.empresa_id}/suspensao", {"suspender": True, "motivo": " Fatura em aberto "}).status_code == 200
    # Por fora o login responde como senha errada (R-32); quem estava logado vê o motivo ao ser desconectado.
    negado = cliente.post("/api/publico/entrar", json={"email": conta.email, "senha": SENHA})
    assert negado.status_code == 401 and negado.json() == {"erro": "E-mail ou senha incorretos."}
    caiu = conta.get("/api/eu")
    assert caiu.status_code == 401 and "Fatura em aberto" in caiu.json()["erro"]
    suspensa = op.get(f"/api/console/contas/{conta.empresa_id}").json()
    assert suspensa["ativa"] is False and suspensa["bloqueioMotivo"] == "Fatura em aberto" and suspensa["saude"]["nivel"] == "SUSPENSA"
    assert conta.empresa_id in [c["id"] for c in op.get("/api/console/contas?situacao=suspensas").json()["lista"]]
    de_novo = op.post(f"/api/console/contas/{conta.empresa_id}/suporte").json()["token"]
    assert cliente.get("/api/eu", headers={"Authorization": f"Bearer {de_novo}"}).status_code == 200
    assert op.put(f"/api/console/contas/{conta.empresa_id}/suspensao", {"suspender": False}).status_code == 200
    assert cliente.post("/api/publico/entrar", json={"email": conta.email, "senha": SENHA}).status_code == 200

    h = op.get(f"/api/console/contas/{conta.empresa_id}/historico").json()
    assert set(h[0]) == {"em", "acao", "acaoNome", "quem", "detalhe"}
    assert [x["detalhe"] for x in h if x["acao"] == "VANTIA_CONTA"] == ["Conta reativada", "Conta suspensa: Fatura em aberto"]
    assert all(x["quem"].endswith(" (Vantia Tech)") for x in h if x["acao"].startswith("VANTIA"))
    assert h[-1]["acao"] == "CONTA_CRIADA" and h[-1]["acaoNome"] == "Conta criada"


# ---------------------------------------------------------------- equipe Vantia


def test_equipe_vantia(cliente):
    op = console(cliente)
    email = f"novo-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": " Nova Pessoa ", "email": email.upper()})
    assert n.status_code == 201 and set(n.json()) == {"operador", "senhaProvisoria"}
    n = n.json()
    assert n["operador"]["nome"] == "Nova Pessoa" and n["operador"]["email"] == email and n["operador"]["trocarSenha"] is True
    prov, id_ = n["senhaProvisoria"], n["operador"]["id"]
    repetido = op.post("/api/console/operadores", {"nome": "Outra", "email": email})
    assert repetido.status_code == 409 and repetido.json() == {"erro": "Este e-mail já está na equipe."}
    invalido = op.post("/api/console/operadores", {"nome": " ", "email": email})
    assert invalido.status_code == 400 and invalido.json() == {"erro": "Informe nome e e-mail."}
    assert id_ in [o["id"] for o in op.get("/api/console/operadores").json()]  # o 409 não desfez o resto da requisição

    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    assert e["token"] is None and e["trocarSenha"] is True and e["qrSvg"].startswith("<svg")
    tok = cliente.post("/api/console/publico/configurar-2fa",
                       json={"desafio": e["configurar"], "codigo": seguranca.totp_agora(e["segredo"])}).json()["token"]
    novo = Operador(cliente, tok)
    errada = novo.put("/api/console/eu/senha", {"atual": "errada", "nova": "outraSenha99"})
    assert errada.status_code == 400 and errada.json() == {"erro": "A senha atual não confere."}
    assert novo.put("/api/console/eu/senha", {"atual": prov, "nova": "curta"}).status_code == 400
    trocou = novo.put("/api/console/eu/senha", {"atual": prov, "nova": "outraSenha99"})
    assert trocou.status_code == 200
    # Trocar a senha encerra a sessão antiga; a tela segue com o token novo da resposta.
    assert novo.get("/api/console/eu").status_code == 401
    novo = Operador(cliente, trocou.json()["token"])
    eu = novo.get("/api/console/eu").json()
    assert eu["trocarSenha"] is False and eu["doisFatores"] is True

    # Refazer as duas etapas: no próximo login configura de novo.
    assert op.post(f"/api/console/operadores/{id_}/zerar-2fa").status_code == 200
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "outraSenha99"}).json()
    assert e["configurar"] and e["segredo"] and e["trocarSenha"] is False
    tok, seg = entrar_no_console(cliente, email, "outraSenha99")
    novo = Operador(cliente, tok)

    # Ninguém desativa o próprio acesso; desativado, o token para de valer na hora.
    proprio = novo.put(f"/api/console/operadores/{id_}/ativo", {"ativo": False})
    assert proprio.status_code == 400 and proprio.json() == {"erro": "Você não pode desativar o próprio acesso."}
    assert op.put(f"/api/console/operadores/{id_}/ativo", {"ativo": False}).status_code == 200
    fora = novo.get("/api/console/contas")
    assert fora.status_code == 401 and fora.json() == {"erro": "Acesso ao Console desativado."}
    assert cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "outraSenha99"}).status_code == 401
    assert op.put(f"/api/console/operadores/{id_}/ativo", {"ativo": True}).status_code == 200
    # Reativado, o token antigo não volta a valer: entra de novo.
    assert novo.get("/api/console/contas").status_code == 401
    tok, _ = entrar_no_console(cliente, email, "outraSenha99", seg)
    assert Operador(cliente, tok).get("/api/console/contas").status_code == 200
    nada = op.put("/api/console/operadores/999999999/ativo", {"ativo": True})
    assert nada.status_code == 404 and nada.json() == {"erro": "Operador não encontrado."}
    assert op.post("/api/console/operadores/999999999/zerar-2fa").status_code == 404


# ---------------------------------------------------------------- carteira


def test_precos_e_receita_mensal(cliente):
    op = console(cliente)
    plano = _novo_plano(op, 200, ["propostas"])
    assert op.put("/api/console/modulos/leads/preco", {"precoMensal": 90}).status_code == 200
    leads = next(m for m in op.get("/api/console/modulos").json() if m["chave"] == "leads")
    assert leads["precoMensal"] == 90
    c = Criada(op, plano, 0)

    antes = c.conta()
    assert antes["testeAte"] is None and antes["pagoDesde"] == hoje().isoformat()
    assert antes["valorMensal"] == 200 and antes["valorCombinado"] is None

    ed = {"planoId": plano, "extras": ["leads"], "maxUsuarios": None, "observacao": "pagamento dia 10", "valorCombinado": None}
    assert op.put(f"/api/console/contas/{c.id}", ed).status_code == 200
    d = c.conta()
    assert d["valorTabela"] == 290 and d["valorMensal"] == 290

    ed["valorCombinado"] = 250
    assert op.put(f"/api/console/contas/{c.id}", ed).status_code == 200
    d = c.conta()
    assert d["valorMensal"] == 250 and d["valorCombinado"] == 250 and d["valorTabela"] == 290

    painel = op.get("/api/console/painel").json()
    assert set(painel) == {"ativas", "pagantes", "emTeste", "suspensas", "receitaMensal", "receitaEmTeste", "ticketMedio",
                           "novas30dias", "convertidas30dias", "testesEncerrados30dias", "semPreco", "usaram7dias",
                           "testesAcabando", "emRisco", "atencao", "porPlano"}
    assert painel["receitaMensal"] >= 250 and painel["ticketMedio"] > 0
    do_plano = next(x for x in painel["porPlano"] if x["plano"] == d["plano"])
    assert do_plano == {"plano": d["plano"], "contas": 1, "receita": 250}
    assert [x["receita"] for x in painel["porPlano"]] == sorted((x["receita"] for x in painel["porPlano"]), reverse=True)

    h = c.historico().lower()
    for trecho in ("conta criada", "já como cliente pagante", "extras + leads", "valor combinado tabela → r$ 250,00", "anotação interna"):
        assert trecho in h
    # Preço inválido é recusado.
    assert op.put("/api/console/modulos/leads/preco", {"precoMensal": -5}).status_code == 400
    # Sem preço: o extra deixa de entrar no valor de tabela.
    assert op.put("/api/console/modulos/leads/preco", {"precoMensal": None}).status_code == 200
    assert c.conta()["valorTabela"] == 200
    assert reais(Decimal("1234567.5")) == "R$ 1.234.567,50"


def test_teste_gratis_do_inicio_ao_fim(cliente):
    op = console(cliente)
    plano = _novo_plano(op, 150, ["propostas"])
    c = Criada(op, plano, 14)
    em14 = (hoje() + dt.timedelta(days=14)).isoformat()
    assert c.conta()["testeAte"] == em14 and c.conta()["pagoDesde"] is None
    assert c.id in [x["id"] for x in op.get("/api/console/contas?situacao=teste").json()["lista"]]
    assert c.id not in [x["id"] for x in op.get("/api/console/contas?situacao=pagantes").json()["lista"]]

    admin = c.entrar()
    assert admin.get("/api/eu").json()["empresa"]["testeAte"] == em14

    # 3 dias antes: e-mail para o administrador (uma vez só).
    with como_sistema() as s:
        s.execute(text("update empresas set teste_ate = :d where id = :i"), {"d": hoje() + dt.timedelta(days=2), "i": c.id})
    servico.verificar_testes()
    servico.verificar_testes()
    avisos = [x.email for x in correio.simulados() if x.email.para == c.email and "teste grátis termina" in x.email.assunto]
    assert len(avisos) == 1
    assert avisos[0].texto.startswith("Olá, Dona.\n\nO teste grátis do Vantia CRM da Empresa ") and config().url_publica.rstrip("/") in avisos[0].texto

    # Passou da data: conta suspensa e o cliente vê o motivo.
    with como_sistema() as s:
        s.execute(text("update empresas set teste_ate = :d where id = :i"), {"d": hoje() - dt.timedelta(days=1), "i": c.id})
    servico.verificar_testes()
    parada = c.conta()
    assert parada["ativa"] is False and parada["bloqueioMotivo"] == servico.MOTIVO_TESTE == "O período de teste grátis terminou"
    negado = admin.get("/api/eu")
    assert negado.status_code == 401 and "teste grátis terminou" in negado.json()["erro"]

    # Reabrir: volta a funcionar com a nova data.
    fora = op.put(f"/api/console/contas/{c.id}/teste", {"dias": 0})
    assert fora.status_code == 400 and fora.json() == {"erro": "Teste grátis: de 1 a 90 dias."}
    assert op.put(f"/api/console/contas/{c.id}/teste", {"dias": 7}).status_code == 200
    reaberta = c.conta()
    assert reaberta["ativa"] is True and reaberta["testeAte"] == (hoje() + dt.timedelta(days=7)).isoformat()
    assert admin.get("/api/eu").status_code == 200

    # Fechou: vira pagante com valor combinado.
    assert op.post(f"/api/console/contas/{c.id}/converter", {"valorCombinado": 120}).status_code == 200
    paga = c.conta()
    assert paga["testeAte"] is None and paga["valorMensal"] == 120 and paga["pagoDesde"] == hoje().isoformat()
    assert admin.get("/api/eu").json()["empresa"]["testeAte"] is None
    ja_paga = op.post(f"/api/console/contas/{c.id}/converter", {})
    assert ja_paga.status_code == 400 and ja_paga.json() == {"erro": "Esta conta já é cliente pagante."}
    assert op.put(f"/api/console/contas/{c.id}/teste", {"dias": 7}).status_code == 400

    h = c.historico()
    for trecho in ("em teste grátis até", "Aviso de fim do teste", "Teste grátis acabou", "Teste reaberto", "Virou cliente pagante", "R$ 120,00"):
        assert trecho in h
    painel = op.get("/api/console/painel").json()
    assert painel["convertidas30dias"] >= 1 and painel["testesEncerrados30dias"] >= 1


def test_converter_sem_corpo_usa_o_preco_de_tabela(cliente):
    op = console(cliente)
    c = Criada(op, _novo_plano(op, 80, []), 30)
    painel = op.get("/api/console/painel").json()
    assert c.id in [x["id"] for x in painel["testesAcabando"]] or painel["emTeste"] > 10
    assert painel["receitaEmTeste"] >= 80
    r = cliente.post(f"/api/console/contas/{c.id}/converter", headers=op.h)  # sem corpo nenhum, como o Java aceitava
    assert r.status_code == 200, r.text
    paga = c.conta()
    assert paga["testeAte"] is None and paga["valorCombinado"] is None and paga["valorMensal"] == 80
    assert "R$ 80,00/mês" in c.historico()


def test_saude_e_implantacao(cliente):
    op = console(cliente)
    c = Criada(op, _novo_plano(op, 100, ["propostas"]), 0)
    s = c.conta()["saude"]
    assert set(s) == {"nivel", "motivos", "usuariosAtivos7", "usuariosAtivos30", "oportunidades30", "mensagens30", "passosFeitos",
                      "passosTotal", "passos", "whatsappConectado", "whatsappFalhas7", "lojas", "lojasErros7"}
    assert s["passosFeitos"] == 0 and s["usuariosAtivos7"] == 0 and s["whatsappConectado"] is None
    assert [p["chave"] for p in s["passos"]] == ["empresa", "equipe", "entraram", "clientes", "oportunidade"]

    admin = c.entrar()
    with transacao(c.id) as t:
        t.add(Organizacao(nome="Primeiro Cliente"))
    r = _novo_usuario(admin)
    assert r.status_code == 201, r.text
    membro = r.json()
    assert cliente.post("/api/publico/entrar", json={"email": membro["usuario"]["email"], "senha": membro["senhaProvisoria"]}).status_code == 200
    s = c.conta()["saude"]
    assert s["usuariosAtivos7"] == 2
    assert {"chave": "clientes", "nome": "Clientes cadastrados", "feito": True} in s["passos"]
    assert {"chave": "equipe", "nome": "Equipe convidada", "feito": True} in s["passos"]
    assert {"chave": "oportunidade", "nome": "Primeira oportunidade lançada", "feito": False} in s["passos"]
    assert s["nivel"] == "BOA" and s["motivos"] == []

    # Conta antiga, parada há 15 dias e com implantação pela metade: risco.
    with como_sistema() as t:
        t.execute(text("update empresas set criado_em = :d where id = :i"), {"d": agora() - dt.timedelta(days=30), "i": c.id})
        t.execute(text("update usuarios set ultimo_acesso = :d where empresa_id = :i"), {"d": agora() - dt.timedelta(days=15), "i": c.id})
    s = c.conta()["saude"]
    assert s["nivel"] == "RISCO"
    assert "Ninguém entra há 15 dias" in s["motivos"] and any(m.startswith("Implantação parada") for m in s["motivos"])
    assert c.id in [x["id"] for x in op.get("/api/console/contas?situacao=risco").json()["lista"]]
    assert c.id in [x["id"] for x in op.get("/api/console/painel").json()["emRisco"]]

    # Plano com WhatsApp e lojas ganha os passos das integrações.
    com_canais = Criada(op, _novo_plano(op, None, ["whatsapp", "lojas"]), 0).conta()
    assert [p["chave"] for p in com_canais["saude"]["passos"]][-2:] == ["whatsapp", "lojas"]
    assert com_canais["saude"]["whatsappConectado"] is False and com_canais["valorMensal"] is None


def test_lista_de_contas_resumo_e_busca(cliente, conta):
    op = console(cliente)
    c = Criada(op, _plano(op, "Essencial"), 14)
    r = op.get("/api/console/contas").json()
    assert set(r) == {"contas", "ativas", "suspensas", "ativas7dias", "novas30dias", "emTeste", "emRisco", "lista"}
    assert r["contas"] == len(r["lista"]) == r["ativas"] + r["suspensas"] and r["emTeste"] >= 1 and r["novas30dias"] >= 2
    da_lista = next(x for x in r["lista"] if x["id"] == c.id)
    assert set(da_lista) == {"id", "nome", "documento", "segmento", "segmentoNome", "planoId", "plano", "extras", "maxUsuarios",
                             "modulos", "limiteUsuarios", "observacao", "ativa", "bloqueioMotivo", "criadoEm", "usuarios",
                             "oportunidades", "ultimoAcesso", "admin", "adminEmail", "testeAte", "pagoDesde", "valorCombinado",
                             "valorTabela", "valorMensal", "saude"}
    assert da_lista["segmento"] == "SERVICOS" and da_lista["limiteUsuarios"] == 3 and da_lista["maxUsuarios"] is None
    # A lista vem da mais nova para a mais antiga; a busca vale por empresa, e-mail do administrador ou CNPJ.
    assert [x["criadoEm"] for x in r["lista"]] == sorted((x["criadoEm"] for x in r["lista"]), reverse=True)
    assert [x["id"] for x in op.get("/api/console/contas", params={"q": c.email.upper()}).json()["lista"]] == [c.id]
    assert conta.empresa_id in [x["id"] for x in op.get("/api/console/contas", params={"q": f" {conta.empresa.lower()} "}).json()["lista"]]
    with como_sistema() as s:
        s.execute(text("update empresas set documento = :d where id = :i"), {"d": f"{c.id:014d}", "i": c.id})
    assert [x["id"] for x in op.get("/api/console/contas", params={"q": f"{c.id:014d}"[:2] + "." + f"{c.id:014d}"[2:]}).json()["lista"]] == [c.id]
    assert op.get("/api/console/contas", params={"q": "nao-existe-" + uuid.uuid4().hex}).json()["lista"] == []
    assert len(op.get("/api/console/contas?situacao=inventada").json()["lista"]) == r["contas"]
    # Com o CNPJ preenchido, o primeiro passo da implantação está feito.
    assert op.get(f"/api/console/contas/{c.id}").json()["saude"]["passos"][0] == {"chave": "empresa", "nome": "Dados da empresa (CNPJ)", "feito": True}

