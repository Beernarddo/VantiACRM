"""Conta e acesso: cadastro, login, senha provisória, verificação em duas etapas, esqueci minha
senha, sessão de suporte e auditoria. (Porte de ContaEAcessoTest e das partes do CRM de
ConsoleESegurancaTest.)"""
import re
import uuid

from sqlalchemy import text

from conftest import SENHA
from vantia.modulos.comum import email as correio
from vantia.nucleo import seguranca
from vantia.nucleo.db import como_sistema


def _email(prefixo: str = "x") -> str:
    return f"{prefixo}-{uuid.uuid4()}@teste.com"


def _entrar(cliente, email, senha):
    return cliente.post("/api/publico/entrar", json={"email": email, "senha": senha})


def _esquecer_codigo(usuario_id: int) -> None:
    """Atalho só dos testes: esquece o último código do app aceito (dois usos seguidos nos mesmos 30 s)."""
    with como_sistema() as s:
        s.execute(text("update usuarios set totp_ultimo_passo = null where id = :i"), {"i": usuario_id})


def _get(cliente, url, token=None):
    return cliente.get(url, headers={"Authorization": f"Bearer {token}"} if token else {})


def test_cadastro_cria_empresa_com_admin_e_login_funciona(cliente, nova_conta):
    a = nova_conta("Loja do Zé")
    assert a.eu["usuario"]["papel"] == "ADMIN"
    assert a.eu["empresa"]["nome"] == "Loja do Zé"
    assert "senhaHash" not in a.eu["usuario"] and "senha_hash" not in a.eu["usuario"]
    assert a.eu["suporteVantia"] is None
    # Conta criada pelo site fica no plano de cadastro (Completo), em teste grátis.
    assert a.eu["empresa"]["plano"] == "Completo"
    assert "leads" in a.eu["empresa"]["modulos"]
    assert a.eu["empresa"]["testeAte"] is not None
    r = _entrar(cliente, a.email.upper(), SENHA)
    assert r.status_code == 200
    assert r.json()["token"] and r.json()["trocarSenha"] is False and r.json()["desafio"] is None


def test_cadastro_valida_os_campos(cliente):
    base = {"empresa": "E", "nome": "N", "email": _email(), "senha": SENHA}
    for campo, valor, msg in [("empresa", " ", "Informe o nome da empresa."), ("nome", None, "Informe seu nome."),
                              ("email", "sem-arroba", "E-mail inválido."), ("senha", "", "Informe uma senha."),
                              ("empresa", "x" * 161, "Nome da empresa muito longo."),
                              ("segmento", "PADARIA", "Tipo de negócio inválido.")]:
        r = cliente.post("/api/publico/cadastro", json={**base, campo: valor})
        assert r.status_code == 400 and r.json() == {"erro": msg}, (campo, r.text)
    assert cliente.post("/api/publico/cadastro", content=b"{lixo", headers={"Content-Type": "application/json"}).json() == {"erro": "Dados inválidos."}


def test_senha_errada_e_email_inexistente_dao_a_mesma_resposta(cliente, conta):
    errada = _entrar(cliente, conta.email, "outraSenha1")
    inexistente = _entrar(cliente, _email("ninguem"), "outraSenha1")
    assert errada.status_code == 401 and inexistente.status_code == 401
    assert errada.json() == inexistente.json() == {"erro": "E-mail ou senha incorretos."}


def test_bloqueia_depois_de_cinco_senhas_erradas(cliente, conta):
    for _ in range(5):
        _entrar(cliente, conta.email, "errada123")
    r = _entrar(cliente, conta.email, SENHA)
    assert r.status_code == 429
    assert "15 minutos" in r.json()["erro"]


def test_email_e_unico_entre_empresas(cliente, nova_conta):
    a, b = nova_conta("A"), nova_conta("B")
    r = cliente.post("/api/publico/cadastro", json={"empresa": "C", "nome": "C", "email": a.email, "senha": SENHA})
    # A resposta não afirma que o e-mail é de um cliente (R-06/N-10).
    assert r.status_code == 409 and "já tem uma conta. Entre com ele" not in r.json()["erro"] and "Esqueci minha senha" in r.json()["erro"]
    r = b.post("/api/usuarios", {"nome": "Copia", "email": a.email, "papel": "VENDEDOR"})
    assert r.status_code == 409 and r.json()["erro"].startswith("Este e-mail não pode ser usado aqui.")
    # A falha não deixa a conta B quebrada.
    assert len(b.get("/api/usuarios").json()) == 1


def test_senha_fraca_nao_passa(cliente):
    for senha, msg in [("12345678", "Use letras e números na senha."), ("abc1", "A senha precisa ter pelo menos 8 caracteres.")]:
        r = cliente.post("/api/publico/cadastro", json={"empresa": "E", "nome": "N", "email": _email("f"), "senha": senha})
        assert r.status_code == 400 and r.json()["erro"] == msg


def test_sem_token_ou_token_invalido_da_401(cliente):
    assert _get(cliente, "/api/eu").status_code == 401
    assert _get(cliente, "/api/eu").json() == {"erro": "Entre na sua conta para continuar."}
    assert _get(cliente, "/api/eu", "lixo.lixo.lixo").status_code == 401


def test_vendedor_nao_gerencia_usuarios_nem_empresa(conta):
    v = conta.novo_usuario("VENDEDOR")
    assert v.get("/api/usuarios").status_code == 403
    assert v.get("/api/usuarios").json() == {"erro": "Você não tem permissão para isso."}
    assert v.post("/api/usuarios", {"nome": "X", "email": _email(), "papel": "ADMIN"}).status_code == 403
    assert v.put("/api/empresa", {"nome": "Hack"}).status_code == 403
    assert v.get("/api/empresa").status_code == 200


def test_gestor_ve_usuarios_mas_nao_cria(conta):
    g = conta.novo_usuario("GESTOR")
    assert g.get("/api/usuarios").status_code == 200
    assert g.post("/api/usuarios", {"nome": "X", "email": _email(), "papel": "VENDEDOR"}).status_code == 403


def test_senha_provisoria_so_libera_a_troca_de_senha(cliente, conta):
    email = _email("novo")
    criado = conta.post("/api/usuarios", {"nome": "Novo", "email": email, "papel": "VENDEDOR"})
    assert criado.status_code == 201
    assert criado.json()["usuario"]["trocarSenha"] is True and criado.json()["usuario"]["email"] == email
    provisoria = criado.json()["senhaProvisoria"]

    sessao = _entrar(cliente, email, provisoria).json()
    assert sessao["trocarSenha"] is True
    token = sessao["token"]
    bloqueado = _get(cliente, "/api/empresa", token)
    assert bloqueado.status_code == 403 and bloqueado.json()["erro"] == "Troque a senha provisória para continuar."
    assert _get(cliente, "/api/eu", token).status_code == 200
    h = {"Authorization": f"Bearer {token}"}
    assert cliente.put("/api/eu/senha", headers=h, json={"atual": "errada", "nova": "minhaSenha99"}).json()["erro"] == "A senha atual não confere."
    assert cliente.put("/api/eu/senha", headers=h, json={"atual": provisoria, "nova": provisoria}).json()["erro"] == "A nova senha precisa ser diferente da atual."
    assert cliente.put("/api/eu/senha", headers=h, json={"atual": provisoria}).json()["erro"] == "Informe a nova senha."
    r = cliente.put("/api/eu/senha", headers=h, json={"atual": provisoria, "nova": "minhaSenha99"})
    assert r.status_code == 200 and r.json()["ok"] is True
    # Trocar a senha encerra a sessão antiga; a tela segue com o token novo que veio na resposta.
    assert _get(cliente, "/api/empresa", token).status_code == 401
    assert _get(cliente, "/api/empresa", r.json()["token"]).status_code == 200


def test_desativar_corta_o_acesso_na_hora(cliente, conta):
    email = _email("sai")
    criado = conta.post("/api/usuarios", {"nome": "Sai", "email": email, "papel": "VENDEDOR"}).json()
    token = _entrar(cliente, email, criado["senhaProvisoria"]).json()["token"]

    assert conta.put(f"/api/usuarios/{criado['usuario']['id']}", {"ativo": False}).json()["ativo"] is False

    assert _get(cliente, "/api/eu", token).status_code == 401
    r = _entrar(cliente, email, criado["senhaProvisoria"])
    # Por fora, igual a senha errada (R-32): não confirma que a senha está certa.
    assert r.status_code == 401 and r.json()["erro"] == "E-mail ou senha incorretos."


def test_empresa_nao_fica_sem_admin(conta):
    r = conta.put(f"/api/usuarios/{conta.usuario_id}", {"papel": "VENDEDOR"})
    assert r.status_code == 400 and r.json()["erro"] == "A empresa precisa de pelo menos um administrador ativo."
    r = conta.put(f"/api/usuarios/{conta.usuario_id}", {"ativo": False})
    assert r.status_code == 400 and r.json()["erro"] == "Você não pode desativar o seu próprio acesso."
    assert conta.put(f"/api/usuarios/{conta.usuario_id}", {"papel": "CHEFE"}).json() == {"erro": "Dados inválidos."}


def test_redefinir_senha_invalida_a_senha_antiga(cliente, conta):
    email = _email("r")
    criado = conta.post("/api/usuarios", {"nome": "R", "email": email, "papel": "VENDEDOR"}).json()
    antiga = criado["senhaProvisoria"]
    nova = conta.post(f"/api/usuarios/{criado['usuario']['id']}/redefinir-senha").json()["senhaProvisoria"]
    assert _entrar(cliente, email, antiga).status_code == 401
    assert _entrar(cliente, email, nova).status_code == 200


def test_verificacao_em_duas_etapas(cliente, conta):
    v = conta.novo_usuario("VENDEDOR")

    ini = v.post("/api/eu/2fa").json()
    segredo = ini["segredo"]
    assert ini["qrSvg"].startswith("<svg") and ini["uri"].startswith("otpauth://totp/")
    assert v.post("/api/eu/2fa/ativar", {"codigo": ""}).json()["erro"] == "Digite o código do app."
    assert v.post("/api/eu/2fa/ativar", {"codigo": "000000"}).status_code == 400
    at = v.post("/api/eu/2fa/ativar", {"codigo": seguranca.totp_agora(segredo)}).json()
    assert len(at["codigosRecuperacao"]) == 8
    recuperacao = at["codigosRecuperacao"][0]
    assert re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", recuperacao)
    # Ligar a verificação encerra as outras sessões; esta continua com o token novo.
    assert v.post("/api/eu/2fa").status_code == 401
    v.token = at["token"]
    assert v.post("/api/eu/2fa").status_code == 409
    _esquecer_codigo(v.id)  # o código que ligou não serve para entrar (teste próprio em test_seguranca_acesso)

    # Login agora devolve só o desafio, que não serve como sessão.
    login = _entrar(cliente, v.email, SENHA).json()
    assert login["token"] is None
    desafio = login["desafio"]
    assert _get(cliente, "/api/eu", desafio).status_code == 401
    r = cliente.post("/api/publico/entrar/2fa", json={"desafio": desafio, "codigo": "123456"})
    assert r.status_code == 401 and r.json()["erro"] == "Código não confere."
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": "lixo", "codigo": "123456"}).status_code == 401
    tok = cliente.post("/api/publico/entrar/2fa", json={"desafio": desafio, "codigo": seguranca.totp_agora(segredo)}).json()["token"]
    eu = _get(cliente, "/api/eu", tok)
    assert eu.status_code == 200 and eu.json()["usuario"]["doisFatores"] is True

    # Código de recuperação vale uma vez.
    d2 = _entrar(cliente, v.email, SENHA).json()["desafio"]
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d2, "codigo": recuperacao}).status_code == 200
    d3 = _entrar(cliente, v.email, SENHA).json()["desafio"]
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d3, "codigo": recuperacao}).status_code == 401

    # Admin desliga a de quem perdeu o celular (o vendedor não desliga a de ninguém).
    assert v.delete(f"/api/usuarios/{conta.usuario_id}/2fa").status_code == 403
    assert conta.delete(f"/api/usuarios/{v.id}/2fa").status_code == 200
    assert _entrar(cliente, v.email, SENHA).json()["token"] is not None
    sup = conta.suporte()
    assert sup.get("/api/auditoria?acao=2FA_ATIVADA").json()["total"] == 1
    assert sup.get("/api/auditoria?acao=2FA_DESATIVADA").json()["itens"][0]["detalhe"].endswith("(pelo administrador)")
    assert sup.get("/api/auditoria?acao=LOGIN_2FA_FALHOU").json()["total"] == 2


def test_a_propria_pessoa_desliga_as_duas_etapas_com_a_senha(conta):
    segredo = conta.post("/api/eu/2fa").json()["segredo"]
    conta.token = conta.post("/api/eu/2fa/ativar", {"codigo": seguranca.totp_agora(segredo)}).json()["token"]
    r = conta.post("/api/eu/2fa/desativar", {"senha": "errada"})
    assert r.status_code == 400 and r.json()["erro"] == "Senha não confere."
    r = conta.post("/api/eu/2fa/desativar", {"senha": SENHA}).json()
    assert r["ok"] is True
    conta.token = r["token"]
    assert conta.get("/api/eu").json()["usuario"]["doisFatores"] is False


def test_esqueci_minha_senha_e_auditoria(cliente, conta, monkeypatch):
    monkeypatch.setenv("VANTIA_DEV_MOSTRAR_LINKS", "1")  # sem SMTP o link só existe à vista com esta chave (N-05)
    _entrar(cliente, conta.email, "errada-123")
    assert cliente.post("/api/publico/esqueci", json={"email": "ninguem@nada.com"}).json() == {"ok": True}
    assert cliente.post("/api/publico/esqueci", json={"email": conta.email.upper()}).status_code == 200

    enviado = next(x for x in correio.simulados() if x.email.para == conta.email)
    assert enviado.email.assunto == "Vantia CRM: crie uma nova senha"
    token = re.search(r"#/redefinir/([A-Za-z0-9_-]+)", enviado.email.texto).group(1)
    assert cliente.post("/api/publico/redefinir", json={"token": token, "senha": "curta"}).status_code == 400
    assert cliente.post("/api/publico/redefinir", json={"token": token, "senha": "outraSenha99"}).json() == {"ok": True}
    usado = cliente.post("/api/publico/redefinir", json={"token": token, "senha": "outraSenha98"})
    assert usado.status_code == 400 and "já foi usado ou venceu" in usado.json()["erro"]
    assert _entrar(cliente, conta.email, SENHA).status_code == 401
    conta.token = _entrar(cliente, conta.email, "outraSenha99").json()["token"]

    sup = conta.suporte()
    aud = sup.get("/api/auditoria").json()
    acoes = [i["acao"] for i in aud["itens"]]
    for esperada in ("CONTA_CRIADA", "LOGIN_FALHOU", "SENHA_ESQUECIDA", "SENHA_REDEFINIDA", "LOGIN", "VANTIA_ACESSO"):
        assert esperada in acoes, esperada
    item = next(i for i in aud["itens"] if i["acao"] == "LOGIN_FALHOU")
    assert item["acaoNome"] == "Senha errada" and item["usuarioId"] == conta.usuario_id and item["ip"]
    v = conta.novo_usuario("VENDEDOR")
    assert v.get("/api/auditoria").status_code == 403
    # O administrador do cliente vê a auditoria da própria empresa, com as entradas do suporte (R-19).
    assert "VANTIA_ACESSO" in [i["acao"] for i in conta.get("/api/auditoria").json()["itens"]]
    criados = sup.get(f"/api/auditoria?acao=USUARIO_CRIADO&usuarioId={conta.usuario_id}").json()
    assert criados["total"] == 1 and criados["pagina"] == 0 and criados["totalPaginas"] == 1
    assert sup.get("/api/auditoria?de=2000-01-01&ate=2000-01-02").json()["total"] == 0
    assert sup.get("/api/auditoria?de=ontem").status_code == 400
    assert sup.get("/api/auditoria/acoes").json()["LOGIN"] == "Entrou"


def test_link_de_nova_senha_vencido_nao_vale(cliente, conta, monkeypatch):
    monkeypatch.setenv("VANTIA_DEV_MOSTRAR_LINKS", "1")
    cliente.post("/api/publico/esqueci", json={"email": conta.email})
    enviado = next(x for x in correio.simulados() if x.email.para == conta.email)
    token = re.search(r"#/redefinir/([A-Za-z0-9_-]+)", enviado.email.texto).group(1)
    with como_sistema() as s:
        s.execute(text("update senha_tokens set expira_em = expira_em - interval '2 hours' where usuario_id = :u"), {"u": conta.usuario_id})
    assert cliente.post("/api/publico/redefinir", json={"token": token, "senha": "outraSenha99"}).status_code == 400
    assert _entrar(cliente, conta.email, SENHA).status_code == 200


def test_sessao_de_suporte_e_conta_suspensa(cliente, conta):
    ajuste = {"modulosDesligados": ["agenda"]}
    # O administrador do cliente não mexe na personalização.
    assert conta.put("/api/empresa/personalizacao", ajuste).status_code == 403
    sup = conta.suporte()
    eu = sup.get("/api/eu").json()
    assert eu["suporteVantia"] == "Suporte Teste" and eu["usuario"]["id"] == conta.usuario_id
    assert sup.put("/api/empresa/personalizacao", ajuste).status_code == 200
    aud = sup.get("/api/auditoria").json()["itens"]
    acesso = next(i for i in aud if i["acao"] == "VANTIA_ACESSO")
    assert acesso["usuarioNome"] == "Suporte Teste (Vantia Tech)" and acesso["usuarioId"] is None
    config = next(i for i in aud if i["acao"] == "CONFIGURACAO")
    assert config["usuarioNome"].endswith("(suporte Vantia: Suporte Teste)")

    # Suspensa: o login mostra o motivo, a sessão do cliente cai e o suporte ainda entra.
    with como_sistema() as s:
        s.execute(text("update empresas set ativa = false, bloqueio_motivo = 'Fatura em aberto' where id = :i"), {"i": conta.empresa_id})
    negado = _entrar(cliente, conta.email, SENHA)
    # Por fora o login responde como senha errada (R-32); o motivo vai por e-mail a quem acertou a senha.
    assert negado.status_code == 401 and negado.json() == {"erro": "E-mail ou senha incorretos."}
    assert any(x.email.para == conta.email and "Fatura em aberto" in x.email.texto for x in correio.simulados())
    caiu = conta.get("/api/eu")
    assert caiu.status_code == 401 and "Fatura em aberto" in caiu.json()["erro"]
    assert conta.suporte().get("/api/eu").status_code == 200
    with como_sistema() as s:
        s.execute(text("update empresas set ativa = true, bloqueio_motivo = null where id = :i"), {"i": conta.empresa_id})
    assert _entrar(cliente, conta.email, SENHA).status_code == 200


def test_conta_criada_pela_vantia_entra_com_senha_provisoria(cliente):
    from vantia.modulos.auth.servico import criar_conta_cliente
    from vantia.modulos.plano import servico as planos

    essencial = next(p["id"] for p in planos.planos() if p["nome"] == "Essencial")
    email = _email("dono")
    c = criar_conta_cliente("Loja do Zé", "Zé Dono", email.upper(), "ECOMMERCE", essencial)
    assert c["email"] == email and len(c["senhaProvisoria"]) == 10
    sessao = _entrar(cliente, email, c["senhaProvisoria"]).json()
    assert sessao["trocarSenha"] is True
    h = {"Authorization": f"Bearer {sessao['token']}"}
    novo = cliente.put("/api/eu/senha", headers=h, json={"atual": c["senhaProvisoria"], "nova": SENHA}).json()["token"]
    h = {"Authorization": f"Bearer {novo}"}  # a troca encerra a sessão da senha provisória
    empresa = cliente.get("/api/eu", headers=h).json()["empresa"]
    assert empresa["id"] == c["empresaId"] and empresa["plano"] == "Essencial"
    assert empresa["modulos"] == ["propostas"] and empresa["maxUsuarios"] == 3 and empresa["testeAte"] is None
    assert empresa["segmento"] == "ECOMMERCE"
