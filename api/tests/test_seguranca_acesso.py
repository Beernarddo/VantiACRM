"""Auditoria de segurança de 07/12/2026: login, sessão, cadastro, suporte e Console.
Cada teste traz o achado que ele cobre (R-xx do teste em execução, N-xx da leitura de código) e falhava antes da correção."""
import threading
import time
import uuid

import pytest
from sqlalchemy import text

from apoio_console import OPERADOR, Operador, console, entrar_no_console, liberar_codigo
from conftest import SENHA, Pessoa
from vantia.config import config
from vantia.modulos.comum import email as correio
from vantia.nucleo import acesso, seguranca
from vantia.nucleo.db import como_sistema, transacao
from vantia.nucleo.seguranca import ArmazemEmMemoria, LimiteDeTentativas, limite


def _email(prefixo: str = "s") -> str:
    return f"{prefixo}-{uuid.uuid4()}@teste.com"


def _entrar(c, email, senha, **kw):
    return c.post("/api/publico/entrar", json={"email": email, "senha": senha}, **kw)


def _h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _ip_publico() -> str:
    """Um IP da internet diferente a cada chamada (os limites por IP só valem para IP público)."""
    n = uuid.uuid4().int
    return f"44.{n % 250 + 1}.{(n >> 8) % 250 + 1}.{(n >> 16) % 250 + 1}"


@pytest.fixture()
def de_fora(app):
    """Cliente HTTP que chega "pelo nginx" (conexão de rede interna): `de_fora(ip)` devolve os cabeçalhos
    de uma requisição vinda daquele IP da internet."""
    from fastapi.testclient import TestClient

    async def pelo_nginx(scope, receive, send):
        # A conexão chega à API vinda do contêiner do nginx (rede interna do Docker).
        if scope["type"] == "http":
            scope = {**scope, "client": ("10.0.0.9", 50000)}
        await app(scope, receive, send)

    c = TestClient(pelo_nginx, raise_server_exceptions=False)
    c.vindo_de = lambda ip: {"X-Forwarded-For": ip}
    return c


# ---------------------------------------------------------------- versão de sessão (R-08, N-08, R-26)


def test_trocar_a_senha_derruba_as_outras_sessoes(cliente, conta):
    outra = _entrar(cliente, conta.email, SENHA).json()["token"]
    r = conta.put("/api/eu/senha", {"atual": SENHA, "nova": "novaSenha123"})
    assert r.status_code == 200
    # A sessão que trocou continua (com o token novo); a outra e o token antigo caem.
    caiu = cliente.get("/api/eu", headers=_h(outra))
    assert caiu.status_code == 401 and caiu.json() == {"erro": "Sua sessão terminou. Entre de novo."}
    assert conta.get("/api/eu").status_code == 401
    assert cliente.get("/api/eu", headers=_h(r.json()["token"])).status_code == 200


def test_redefinir_pelo_link_e_pelo_admin_derrubam_as_sessoes(cliente, conta, monkeypatch):
    monkeypatch.setenv("VANTIA_DEV_MOSTRAR_LINKS", "1")
    v = conta.novo_usuario("VENDEDOR")
    # Pelo administrador: a sessão do vendedor cai (antes ficava "403 troque a senha", mas viva).
    assert conta.post(f"/api/usuarios/{v.id}/redefinir-senha").status_code == 200
    assert v.get("/api/eu").status_code == 401
    # Pelo link de "esqueci": a sessão aberta do administrador cai.
    cliente.post("/api/publico/esqueci", json={"email": conta.email})
    import re

    enviado = next(x for x in correio.simulados() if x.email.para == conta.email and "nova senha" in x.email.assunto)
    token = re.search(r"#/redefinir/([A-Za-z0-9_-]+)", enviado.email.texto).group(1)
    assert cliente.post("/api/publico/redefinir", json={"token": token, "senha": "outraSenha99"}).status_code == 200
    assert conta.get("/api/eu").status_code == 401
    assert _entrar(cliente, conta.email, "outraSenha99").status_code == 200


def test_2fa_e_desativacao_derrubam_as_sessoes(cliente, conta):
    v = conta.novo_usuario("VENDEDOR")
    outra = _entrar(cliente, v.email, SENHA).json()["token"]
    segredo = v.post("/api/eu/2fa").json()["segredo"]
    at = v.post("/api/eu/2fa/ativar", {"codigo": seguranca.totp_agora(segredo)}).json()
    # Ligar a verificação: a sessão emitida antes (sem o segundo fator) cai.
    assert cliente.get("/api/leads", headers=_h(outra)).status_code == 401
    v.token = at["token"]
    assert v.get("/api/eu").status_code == 200
    # O administrador desliga a de alguém: as sessões dessa pessoa caem.
    assert conta.delete(f"/api/usuarios/{v.id}/2fa").status_code == 200
    assert v.get("/api/eu").status_code == 401
    # Desativar e reativar: o token antigo não volta a valer.
    v.token = _entrar(cliente, v.email, SENHA).json()["token"]
    assert conta.put(f"/api/usuarios/{v.id}", {"ativo": False}).status_code == 200
    assert conta.put(f"/api/usuarios/{v.id}", {"ativo": True}).status_code == 200
    assert v.get("/api/eu").status_code == 401
    assert _entrar(cliente, v.email, SENHA).status_code == 200


def test_token_sem_versao_vale_como_versao_zero(cliente, conta):
    """Sessões emitidas antes desta versão (sem "sv") continuam valendo até a primeira troca de senha."""
    import jwt as pyjwt

    antigo = pyjwt.encode({"sub": str(conta.usuario_id), "emp": conta.empresa_id, "exp": int(time.time()) + 600},
                          config().jwt_secret, algorithm="HS256")
    assert cliente.get("/api/eu", headers=_h(antigo)).status_code == 200
    conta.put("/api/eu/senha", {"atual": SENHA, "nova": "novaSenha123"})
    assert cliente.get("/api/eu", headers=_h(antigo)).status_code == 401


# ---------------------------------------------------------------- segundo fator sem reuso (R-09, N-26)


def test_codigo_do_app_e_desafio_nao_valem_duas_vezes(cliente, conta):
    segredo = conta.post("/api/eu/2fa").json()["segredo"]
    codigo = seguranca.totp_agora(segredo)
    conta.token = conta.post("/api/eu/2fa/ativar", {"codigo": codigo}).json()["token"]
    # O código que ligou a verificação não serve para entrar em seguida.
    d = _entrar(cliente, conta.email, SENHA).json()["desafio"]
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d, "codigo": codigo}).status_code == 401
    # Um código novo entra uma vez...
    with como_sistema() as s:
        s.execute(text("update usuarios set totp_ultimo_passo = null where id = :i"), {"i": conta.usuario_id})
    limite.limpar_falhas(f"2fa:{conta.usuario_id}")
    corpo = {"desafio": d, "codigo": seguranca.totp_agora(segredo)}
    assert cliente.post("/api/publico/entrar/2fa", json=corpo).status_code == 200
    # ...e o mesmo desafio + código, de novo, não (antes devolvia outra sessão).
    assert cliente.post("/api/publico/entrar/2fa", json=corpo).status_code == 401
    # Desafio novo com o código já usado: recusado também.
    d2 = _entrar(cliente, conta.email, SENHA).json()["desafio"]
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d2, "codigo": corpo["codigo"]}).status_code == 401
    # Só o último desafio emitido vale.
    d3 = _entrar(cliente, conta.email, SENHA).json()["desafio"]
    assert d3 != d2
    with como_sistema() as s:
        s.execute(text("update usuarios set totp_ultimo_passo = null where id = :i"), {"i": conta.usuario_id})
    limite.limpar_falhas(f"2fa:{conta.usuario_id}")
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d2, "codigo": seguranca.totp_agora(segredo)}).status_code == 401
    assert cliente.post("/api/publico/entrar/2fa", json={"desafio": d3, "codigo": seguranca.totp_agora(segredo)}).status_code == 200


def test_totp_passo_recusa_codigo_usado_ou_antigo():
    segredo = seguranca.totp_novo_segredo()
    agora = 1_800_000_000
    passo = agora // 30
    atual, anterior = seguranca.totp_gerar(segredo, passo), seguranca.totp_gerar(segredo, passo - 1)
    assert seguranca.totp_passo(segredo, atual, None, agora) == passo
    assert seguranca.totp_passo(segredo, atual, passo, agora) is None        # o mesmo código de novo
    assert seguranca.totp_passo(segredo, anterior, passo, agora) is None     # um mais antigo que o já aceito
    assert seguranca.totp_passo(segredo, anterior, passo - 2, agora) == passo - 1
    assert seguranca.totp_passo(segredo, "000000x", None, agora) is None


def test_senha_nova_usa_bcrypt_no_custo_configurado(monkeypatch):
    monkeypatch.setenv("VANTIA_BCRYPT_CUSTO", "12")
    h = seguranca.hash_senha("senha-forte-123")
    assert h.startswith("$2b$12$") and seguranca.senha_confere("senha-forte-123", h)
    assert seguranca.hash_fraco("$2b$10$" + "x" * 53) and not seguranca.hash_fraco(h)
    monkeypatch.setenv("VANTIA_BCRYPT_CUSTO", "4")  # abaixo de 10 não é aceito
    assert seguranca.hash_senha("senha-forte-123").startswith("$2b$10$")


# ---------------------------------------------------------------- limite de tentativas (R-12, R-22, N-07)


def test_errar_de_um_ip_nao_tranca_a_pessoa_em_outro(de_fora, conta):
    atacante, vitima = de_fora.vindo_de(_ip_publico()), de_fora.vindo_de(_ip_publico())
    for _ in range(5):
        assert _entrar(de_fora, conta.email, "errada123", headers=atacante).status_code == 401
    # O atacante está travado para este e-mail (mesmo com a senha certa)...
    assert _entrar(de_fora, conta.email, SENHA, headers=atacante).status_code == 429
    # ...e a dona da conta, do IP dela, entra normalmente (antes recebia 429).
    assert _entrar(de_fora, conta.email, SENHA, headers=vitima).status_code == 200


def test_varrer_muitos_emails_do_mesmo_ip_e_freado(de_fora):
    h = de_fora.vindo_de(_ip_publico())
    respostas = [_entrar(de_fora, _email("varre"), "Senha-comum1", headers=h).status_code for _ in range(LimiteDeTentativas.MAXIMO_POR_IP + 1)]
    assert respostas[:LimiteDeTentativas.MAXIMO_POR_IP] == [401] * LimiteDeTentativas.MAXIMO_POR_IP
    assert respostas[-1] == 429
    # Outro IP não é afetado.
    assert _entrar(de_fora, _email("varre"), "Senha-comum1", headers=de_fora.vindo_de(_ip_publico())).status_code == 401


def test_armazem_de_tentativas_tem_memoria_limitada(monkeypatch):
    monkeypatch.setattr(ArmazemEmMemoria, "MAX_CHAVES", 100)
    a = ArmazemEmMemoria()
    for i in range(1000):
        a.somar(f"login:inventado{i}@x.com|1.2.3.{i}", 900)
    assert a.tamanho() <= 100
    # Chave vencida some sozinha.
    a.somar("velha", 0.01)
    time.sleep(0.05)
    assert a.contar("velha", 0.01) == 0
    # A interface que um armazém comum (banco/Redis) precisa ter é só esta.
    lim = LimiteDeTentativas(armazem=a)
    for _ in range(5):
        lim.tentativa_falhou("login", "a@b.com", "44.1.2.3")
    assert lim.tentativa_bloqueada("login", "a@b.com", "44.1.2.3") and not lim.tentativa_bloqueada("login", "a@b.com", "44.9.9.9")
    lim.tentativa_ok("login", "a@b.com", "44.1.2.3")
    assert not lim.tentativa_bloqueada("login", "a@b.com", "44.1.2.3")


def test_desligar_o_limite_so_vale_em_localhost(monkeypatch):
    monkeypatch.setenv("VANTIA_LIMITE_TENTATIVAS", "false")
    assert LimiteDeTentativas().ligado is False
    monkeypatch.setattr(config(), "url_publica", "https://crm.cliente.com.br")
    assert LimiteDeTentativas().ligado is True


# ---------------------------------------------------------------- IP de quem chama (R-28, N-06)


def test_ip_forjado_no_cabecalho_nao_vai_para_a_auditoria(cliente, de_fora, conta):
    # Conexão direta (não veio de um proxy nosso): o cabeçalho é ignorado.
    _entrar(cliente, conta.email, "errada123", headers={"X-Forwarded-For": "6.6.6.6"})
    # Pelo nginx: vale só o que o nginx acrescentou (o último item); o resto é texto do cliente.
    _entrar(de_fora, conta.email, "errada123", headers={"X-Forwarded-For": "6.6.6.6, 44.7.7.7"})
    ips = [i["ip"] for i in conta.get("/api/auditoria?acao=LOGIN_FALHOU").json()["itens"]]
    assert "6.6.6.6" not in ips and "44.7.7.7" in ips and "testclient" in ips


def test_regra_do_ip_do_cliente(monkeypatch):
    ip = acesso.ip_do_cliente
    assert ip("8.8.8.8", "6.6.6.6") == "8.8.8.8"                      # quem conecta direto não escolhe o IP
    assert ip("172.18.0.5", "6.6.6.6, 44.1.1.1") == "44.1.1.1"        # do proxy, o último item
    assert ip("172.18.0.5", None) == "172.18.0.5"
    assert ip("172.18.0.5", "lixo") == "172.18.0.5"
    assert ip("::ffff:10.0.0.1", "44.1.1.1") == "44.1.1.1"
    monkeypatch.setenv("VANTIA_PROXY_SALTOS", "2")                    # proxy de HTTPS + nginx
    assert ip("172.18.0.5", "6.6.6.6, 44.1.1.1, 172.18.0.1") == "44.1.1.1"
    assert ip("172.18.0.5", "44.1.1.1") == "172.18.0.5"               # faltou o item do proxy: não confia
    monkeypatch.setenv("VANTIA_PROXY_SALTOS", "1")
    monkeypatch.setenv("VANTIA_PROXIES_CONFIAVEIS", "192.0.2.0/24")
    assert ip("172.18.0.5", "44.1.1.1") == "172.18.0.5" and ip("192.0.2.7", "44.1.1.1") == "44.1.1.1"
    assert acesso.ip_publico("44.1.1.1") and not acesso.ip_publico("192.168.65.1") and not acesso.ip_publico("testclient")
    assert acesso.grupo_do_ip("2001:4860:4860::8888") == "2001:4860:4860::/64"


# ---------------------------------------------------------------- esqueci a senha (N-05, R-26)


def test_sem_smtp_o_link_de_nova_senha_nao_fica_a_vista(cliente, conta, caplog, monkeypatch):
    monkeypatch.delenv("VANTIA_DEV_MOSTRAR_LINKS", raising=False)
    caplog.set_level("DEBUG")
    antes = len([x for x in correio.simulados() if x.email.para == conta.email])
    assert cliente.post("/api/publico/esqueci", json={"email": conta.email}).json() == {"ok": True}
    assert "#/redefinir/" not in caplog.text and conta.email not in caplog.text
    assert "Pedido de nova senha para a***@t***.com.br" in caplog.text
    assert len([x for x in correio.simulados() if x.email.para == conta.email]) == antes
    # A chave de desenvolvimento só vale em localhost.
    monkeypatch.setenv("VANTIA_DEV_MOSTRAR_LINKS", "1")
    monkeypatch.setattr(config(), "url_publica", "https://crm.cliente.com.br")
    caplog.clear()
    cliente.post("/api/publico/esqueci", json={"email": conta.email})
    assert "#/redefinir/" not in caplog.text
    monkeypatch.setattr(config(), "url_publica", "http://localhost:8091")
    cliente.post("/api/publico/esqueci", json={"email": conta.email})
    assert "#/redefinir/" in caplog.text and "PROIBIDO em produção" in caplog.text


def test_mascarar_email():
    assert seguranca.mascarar_email("maria.silva@empresa.com.br") == "m***@e***.com.br"
    assert seguranca.mascarar_email(None) == "***" and seguranca.mascarar_email("sem-arroba") == "***"


# ---------------------------------------------------------------- cadastro público (R-06, R-16, N-10, R-32)


def test_cadastro_tem_limite_por_ip(de_fora):
    from vantia.modulos.auth.servico import CADASTROS_POR_IP

    h = de_fora.vindo_de(_ip_publico())
    corpo = lambda: {"empresa": "Lixo", "nome": "N", "email": _email("massa"), "senha": SENHA}  # noqa: E731
    for _ in range(CADASTROS_POR_IP):
        assert de_fora.post("/api/publico/cadastro", json=corpo(), headers=h).status_code == 200
    r = de_fora.post("/api/publico/cadastro", json=corpo(), headers=h)
    assert r.status_code == 429 and "uma hora" in r.json()["erro"]
    assert de_fora.post("/api/publico/cadastro", json=corpo(), headers=de_fora.vindo_de(_ip_publico())).status_code == 200


def test_cadastro_com_email_existente_nao_confirma_e_avisa_o_dono(cliente, conta):
    r = cliente.post("/api/publico/cadastro", json={"empresa": "Cópia", "nome": "X", "email": conta.email.upper(), "senha": SENHA})
    assert r.status_code == 409
    assert "já tem uma conta." not in r.json()["erro"] and "Se você já tem uma conta" in r.json()["erro"]
    avisos = [x for x in correio.simulados() if x.email.para == conta.email and x.email.assunto == "Vantia CRM: você já tem uma conta"]
    assert len(avisos) == 1
    # Repetir não enche a caixa do dono do e-mail (um aviso por hora).
    cliente.post("/api/publico/cadastro", json={"empresa": "Cópia", "nome": "X", "email": conta.email, "senha": SENHA})
    assert len([x for x in correio.simulados() if x.email.para == conta.email and "já tem uma conta" in x.email.assunto]) == 1
    with como_sistema() as s:
        assert s.execute(text("select count(*) from empresas where nome = 'Cópia'")).scalar_one() == 0


def test_conta_suspensa_e_usuario_desativado_respondem_como_senha_errada(cliente, conta):
    v = conta.novo_usuario("VENDEDOR")
    conta.put(f"/api/usuarios/{v.id}", {"ativo": False})
    certa, errada = _entrar(cliente, v.email, SENHA), _entrar(cliente, v.email, "outraErrada1")
    assert (certa.status_code, certa.json()) == (errada.status_code, errada.json()) == (401, {"erro": "E-mail ou senha incorretos."})
    with como_sistema() as s:
        s.execute(text("update empresas set ativa = false, bloqueio_motivo = 'Fatura em aberto' where id = :i"), {"i": conta.empresa_id})
    certa, errada = _entrar(cliente, conta.email, SENHA), _entrar(cliente, conta.email, "outraErrada1")
    assert (certa.status_code, certa.json()) == (errada.status_code, errada.json()) == (401, {"erro": "E-mail ou senha incorretos."})
    with como_sistema() as s:
        s.execute(text("update empresas set ativa = true, bloqueio_motivo = null where id = :i"), {"i": conta.empresa_id})
    # A auditoria (que o administrador vê) diferencia os dois casos.
    conta.token = _entrar(cliente, conta.email, SENHA).json()["token"]
    recusas = conta.get("/api/auditoria?acao=LOGIN_RECUSADO").json()["itens"]
    assert len(recusas) == 2 and any("Fatura em aberto" in i["detalhe"] for i in recusas)


def test_email_de_outra_empresa_nao_e_confirmado_e_a_insistencia_para(nova_conta):
    a, b = nova_conta(), nova_conta()
    r = b.post("/api/usuarios", {"nome": "Copia", "email": a.email, "papel": "VENDEDOR"})
    assert r.status_code == 409 and "em uso" not in r.json()["erro"]
    codigos = [b.post("/api/usuarios", {"nome": "Copia", "email": a.email, "papel": "VENDEDOR"}).status_code for _ in range(10)]
    assert codigos[-1] == 429


# ---------------------------------------------------------------- entrada malformada (R-10)


def test_nul_numero_enorme_e_id_gigante_dao_400(conta):
    invalido = (400, {"erro": "Dados inválidos."})
    r = conta.post("/api/usuarios", {"nome": "a\u0000b", "email": _email(), "papel": "VENDEDOR"})
    assert (r.status_code, r.json()) == invalido
    r = conta.put("/api/usuarios/99999999999999999999", {"nome": "x"})
    assert (r.status_code, r.json()) == invalido
    r = conta.get("/api/auditoria?acao=%00")
    assert (r.status_code, r.json()) == invalido
    if any(getattr(x, "path", None) == "/api/leads" for x in conta.c.app.routes):
        for chamada in (lambda: conta.post("/api/leads", {"razaoSocial": "a\u0000b"}), lambda: conta.get("/api/leads?q=%00"),
                        lambda: conta.get("/api/leads/99999999999999999999")):
            r = chamada()
            assert (r.status_code, r.json()) == invalido
    # A conta continua inteira depois das recusas.
    assert conta.get("/api/eu").status_code == 200


def test_preco_do_console_vale_depois_de_arredondar(cliente):
    """R-31: 999999,999 arredondava para 1.000.000,00, que o próprio limite proíbe."""
    op = console(cliente)
    plano = {"nome": f"Plano {uuid.uuid4().hex[:8]}", "modulos": [], "maxUsuarios": 5}
    assert op.post("/api/console/planos", {**plano, "precoMensal": 999999.999}).status_code == 400
    assert op.put("/api/console/modulos/leads/preco", {"precoMensal": "999999.995"}).status_code == 400
    assert op.post("/api/console/planos", {**plano, "nome": "<script>x</script>"}).status_code == 400
    assert op.post("/api/console/planos", {**plano, "precoMensal": 999999.99}).status_code == 201


# ---------------------------------------------------------------- sessão de suporte (R-19, N-23)


def test_suporte_nao_faz_as_acoes_de_posse_da_conta(conta):
    v = conta.novo_usuario("VENDEDOR")
    sup = conta.suporte()
    tentativas = [
        sup.post("/api/usuarios", {"nome": "Porta dos fundos", "email": _email("bd"), "papel": "ADMIN"}),
        sup.put(f"/api/usuarios/{v.id}", {"papel": "ADMIN"}),
        sup.put(f"/api/usuarios/{v.id}", {"ativo": False}),
        sup.post(f"/api/usuarios/{conta.usuario_id}/redefinir-senha"),
        sup.delete(f"/api/usuarios/{v.id}/2fa"),
        sup.put("/api/eu/senha", {"atual": SENHA, "nova": "tomeiAConta1"}),
        sup.post("/api/eu/2fa"),
        sup.put("/api/eu", {"nome": "Outro"}),
    ]
    rotas = {getattr(x, "path", None) for x in conta.c.app.routes}
    if "/api/chaves" in rotas:
        tentativas += [sup.post("/api/chaves", {"nome": "do suporte"}), sup.delete("/api/chaves/1")]
    if "/api/webhooks" in rotas:
        tentativas += [sup.post("/api/webhooks", {"nome": "w", "url": "https://example.com/x", "eventos": ["*"]}),
                       sup.put("/api/webhooks/1", {"nome": "w", "url": "https://example.com/x", "eventos": ["*"]})]
    if "/api/conexoes" in rotas:
        tentativas += [sup.post("/api/conexoes", {"nome": "c", "urlBase": "https://example.com/"}),
                       sup.put("/api/conexoes/1", {"nome": "c", "urlBase": "https://example.com/"})]
    for r in tentativas:
        assert r.status_code == 403, (r.request.method, r.request.url.path, r.text)
        assert r.json()["erro"].startswith("A sessão de suporte não pode ") and r.json()["erro"].endswith("; peça ao administrador da empresa.")
    # Nada mudou, e o administrador continua entrando com a senha dele.
    assert [u["papel"] for u in conta.get("/api/usuarios").json() if u["id"] == v.id] == ["VENDEDOR"]
    assert _entrar(conta.c, conta.email, SENHA).status_code == 200
    # O que o suporte precisa continua aberto.
    assert sup.get("/api/usuarios").status_code == 200
    assert sup.put("/api/empresa/personalizacao", {"modulosDesligados": ["agenda"]}).status_code == 200
    if "/api/chaves" in rotas:
        assert sup.get("/api/chaves").status_code == 200


def test_administrador_ve_a_auditoria_e_e_avisado_do_acesso_do_suporte(conta):
    v, g = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    sup = conta.suporte()
    assert sup.put("/api/empresa/personalizacao", {"modulosDesligados": ["agenda"]}).status_code == 200
    # O administrador vê a própria auditoria, com a entrada do suporte e o que ele fez (antes: 403).
    itens = conta.get("/api/auditoria").json()["itens"]
    acesso_ = next(i for i in itens if i["acao"] == "VANTIA_ACESSO")
    assert acesso_["usuarioNome"] == "Suporte Teste (Vantia Tech)" and acesso_["acaoNome"] == "Suporte da Vantia entrou na conta"
    assert any((i["usuarioNome"] or "").endswith("(suporte Vantia: Suporte Teste)") for i in itens)
    assert conta.get("/api/auditoria/acoes").status_code == 200
    assert v.get("/api/auditoria").status_code == 403 and g.get("/api/auditoria").status_code == 403
    # O sino só avisa coisas do sistema do cliente: o acesso do suporte fica na auditoria e no e-mail.
    for c in (conta, v, sup):
        assert all(i["tipo"] != "SUPORTE" for i in c.get("/api/notificacoes").json()["itens"])
    emails = [x.email for x in correio.simulados() if x.email.para == conta.email and "suporte da Vantia acessou" in x.email.assunto]
    assert len(emails) == 1 and "Suporte Teste" in emails[0].texto


def test_auditoria_nao_pode_ser_apagada_nem_alterada_pela_api(conta):
    from sqlalchemy.exc import DBAPIError

    for sql in ("delete from auditoria", "update auditoria set detalhe = 'x'", "delete from console_auditoria"):
        with pytest.raises(DBAPIError):
            with como_sistema() as s:
                s.execute(text(sql))


def test_sessao_de_suporte_cai_quando_o_operador_e_desativado(cliente, conta):
    op = console(cliente)
    email = f"sup-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": "Suporte Novo", "email": email}).json()
    outro = _operador_pronto(cliente, email, n["senhaProvisoria"])
    s = outro.post(f"/api/console/contas/{conta.empresa_id}/suporte").json()
    sup = Pessoa(cliente, s["token"], conta.usuario_id, conta.email)
    assert sup.get("/api/eu").status_code == 200
    assert op.put(f"/api/console/operadores/{n['operador']['id']}/ativo", {"ativo": False}).status_code == 200
    caiu = sup.get("/api/eu")
    assert caiu.status_code == 401 and "sessão de suporte terminou" in caiu.json()["erro"]


# ---------------------------------------------------------------- Console (R-20, R-21, R-29, R-30, N-14)


def _operador_pronto(cliente, email: str, provisoria: str, nova: str = "senhaDoOperador1") -> Operador:
    """Primeiro acesso completo de um operador novo: configura o app e troca a senha provisória."""
    tok, _ = entrar_no_console(cliente, email, provisoria)
    r = cliente.put("/api/console/eu/senha", headers=_h(tok), json={"atual": provisoria, "nova": nova})
    assert r.status_code == 200, r.text
    return Operador(cliente, r.json()["token"])


def test_console_exige_trocar_a_senha_provisoria(cliente):
    op = console(cliente)
    email = f"prov-{uuid.uuid4()}@vantia.tech"
    prov = op.post("/api/console/operadores", {"nome": "Provisório", "email": email}).json()["senhaProvisoria"]
    tok, _ = entrar_no_console(cliente, email, prov)
    novo = Operador(cliente, tok)
    # Com a provisória só abre "quem sou eu" e a troca de senha (antes abria o Console inteiro).
    for url in ("/api/console/contas", "/api/console/operadores", "/api/console/planos", "/api/console/painel", "/api/console/auditoria"):
        r = novo.get(url)
        assert r.status_code == 403 and r.json() == {"erro": "Troque a senha provisória para continuar."}, url
    assert novo.post("/api/console/contas/1/suporte").status_code == 403
    assert novo.get("/api/console/eu").json()["trocarSenha"] is True
    assert novo.put("/api/console/eu/senha", {"atual": prov, "nova": prov}).status_code == 400
    r = novo.put("/api/console/eu/senha", {"atual": prov, "nova": "agoraSim123"})
    assert r.status_code == 200
    assert Operador(cliente, r.json()["token"]).get("/api/console/contas").status_code == 200


def test_acoes_de_operador_ficam_na_auditoria_do_console(cliente, conta):
    op = console(cliente)
    eu = op.get("/api/console/eu").json()
    email = f"aud-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": "Auditado", "email": email}).json()
    id_ = n["operador"]["id"]
    alvo = f"Auditado ({email})"
    assert op.post(f"/api/console/operadores/{id_}/redefinir-senha").status_code == 200
    assert op.post(f"/api/console/operadores/{id_}/zerar-2fa").status_code == 200
    assert op.put(f"/api/console/operadores/{id_}/ativo", {"ativo": False}).status_code == 200
    assert op.put(f"/api/console/operadores/{id_}/ativo", {"ativo": True}).status_code == 200
    plano = op.post("/api/console/planos", {"nome": f"Plano {uuid.uuid4().hex[:8]}", "modulos": ["leads"], "precoMensal": 100}).json()["id"]
    assert op.put(f"/api/console/planos/{plano}", {"nome": f"Plano {uuid.uuid4().hex[:8]}", "modulos": [], "precoMensal": 150}).status_code == 200
    assert op.put("/api/console/modulos/leads/preco", {"precoMensal": 49.9}).status_code == 200
    c = conta.empresa_id
    assert op.put(f"/api/console/contas/{c}", {"planoId": plano, "extras": ["metas"], "valorCombinado": 80}).status_code == 200
    assert op.put(f"/api/console/contas/{c}/teste", {"dias": 20}).status_code == 200
    assert op.post(f"/api/console/contas/{c}/converter", {"valorCombinado": 90}).status_code == 200
    assert op.put(f"/api/console/contas/{c}/suspensao", {"suspender": True, "motivo": "Teste"}).status_code == 200
    assert op.put(f"/api/console/contas/{c}/suspensao", {"suspender": False}).status_code == 200
    assert op.post(f"/api/console/contas/{c}/suporte").status_code == 200

    r = op.get(f"/api/console/auditoria?operadorId={eu['id']}").json()
    assert set(r) == {"itens", "pagina", "totalPaginas", "total"}
    assert set(r["itens"][0]) == {"id", "acao", "acaoNome", "operadorId", "operadorNome", "alvo", "detalhe", "ip", "em"}
    feitas = {(i["acao"], i["alvo"]) for i in r["itens"]}
    conta_alvo = f"Conta {c}: {conta.empresa}"
    for esperada in [("OPERADOR_CRIADO", alvo), ("OPERADOR_SENHA", alvo), ("OPERADOR_2FA_ZERADA", alvo), ("OPERADOR_DESATIVADO", alvo),
                     ("OPERADOR_REATIVADO", alvo), ("MODULO_PRECO", "leads"), ("CONTA_ALTERADA", conta_alvo), ("TESTE_ESTENDIDO", conta_alvo),
                     ("CONTA_CONVERTIDA", conta_alvo), ("CONTA_SUSPENSA", conta_alvo), ("CONTA_REATIVADA", conta_alvo), ("SUPORTE", conta_alvo)]:
        assert esperada in feitas, esperada
    acoes = {i["acao"] for i in r["itens"]}
    assert {"PLANO_CRIADO", "PLANO_ALTERADO", "LOGIN"} <= acoes
    assert all(i["operadorNome"] == eu["nome"] and i["ip"] for i in r["itens"])
    assert op.get("/api/console/auditoria?acao=SUPORTE").json()["total"] >= 1
    assert op.get("/api/console/auditoria/acoes").json()["SUPORTE"] == "Entrou como suporte numa conta"
    # Senha errada no login do Console também fica registrada.
    cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "errada"})
    assert op.get(f"/api/console/auditoria?acao=LOGIN_FALHOU&operadorId={id_}").json()["total"] == 1
    # Cliente não lê a auditoria do Console.
    assert conta.get("/api/console/auditoria").status_code == 401


def test_zerar_2fa_e_redefinir_senha_derrubam_o_operador(cliente):
    op = console(cliente)
    email = f"cai-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": "Cai", "email": email}).json()
    id_ = n["operador"]["id"]
    alvo = _operador_pronto(cliente, email, n["senhaProvisoria"])
    assert alvo.get("/api/console/contas").status_code == 200
    # Zerar o 2FA: o token já emitido cai (antes seguia valendo por 12 h).
    assert op.post(f"/api/console/operadores/{id_}/zerar-2fa").status_code == 200
    caiu = alvo.get("/api/console/contas")
    assert caiu.status_code == 401 and "terminou" in caiu.json()["erro"]
    tok, _ = entrar_no_console(cliente, email, "senhaDoOperador1")
    alvo = Operador(cliente, tok)
    assert alvo.get("/api/console/contas").status_code == 200
    # Redefinir a senha: cai de novo, a senha antiga não entra e a provisória obriga a trocar.
    prov = op.post(f"/api/console/operadores/{id_}/redefinir-senha").json()["senhaProvisoria"]
    assert alvo.get("/api/console/contas").status_code == 401
    assert cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "senhaDoOperador1"}).status_code == 401
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    assert e["desafio"] and e["trocarSenha"] is True
    assert op.post(f"/api/console/operadores/{op.get('/api/console/eu').json()['id']}/redefinir-senha").status_code == 400


def test_operador_comum_nao_mexe_no_dono_e_o_ultimo_ativo_nao_se_tranca(cliente):
    op = console(cliente)  # está em VANTIA_PLATAFORMA_ADMINS
    dono = op.get("/api/console/eu").json()["id"]
    email = f"comum-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": "Comum", "email": email}).json()
    comum = _operador_pronto(cliente, email, n["senhaProvisoria"])
    # Antes, qualquer operador zerava o 2FA e desativava o dono.
    for r in (comum.post(f"/api/console/operadores/{dono}/zerar-2fa"), comum.put(f"/api/console/operadores/{dono}/ativo", {"ativo": False}),
              comum.post(f"/api/console/operadores/{dono}/redefinir-senha")):
        assert r.status_code == 403 and "administrador da plataforma" in r.json()["erro"]
    assert op.get("/api/console/eu").status_code == 200
    # O único operador ativo não zera o próprio 2FA (ninguém mais entraria no Console).
    with como_sistema() as s:
        outros = [x[0] for x in s.execute(text("select id from operadores where ativo and id <> :i"), {"i": dono})]
        s.execute(text("update operadores set ativo = false where id <> :i"), {"i": dono})
    try:
        r = op.post(f"/api/console/operadores/{dono}/zerar-2fa")
        assert r.status_code == 400 and "único operador ativo" in r.json()["erro"]
    finally:
        with como_sistema() as s:
            s.execute(text("update operadores set ativo = true where id = any(:ids)"), {"ids": outros})


def test_login_do_console_nao_aceita_passo_nem_codigo_repetidos(cliente):
    """R-29: o mesmo desafio + código dava outra sessão; o passo de configurar valia mesmo depois de usado."""
    op = console(cliente)
    email = f"rep-{uuid.uuid4()}@vantia.tech"
    prov = op.post("/api/console/operadores", {"nome": "Repete", "email": email}).json()["senhaProvisoria"]
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    corpo = {"desafio": e["configurar"], "codigo": seguranca.totp_agora(e["segredo"])}
    assert cliente.post("/api/console/publico/configurar-2fa", json=corpo).status_code == 200
    assert cliente.post("/api/console/publico/configurar-2fa", json=corpo).status_code == 401   # passo já usado
    # Segundo login: o código já aceito não vale; um novo vale uma vez; o passo antigo morre com o novo login.
    d1 = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()["desafio"]
    assert cliente.post("/api/console/publico/codigo", json={"desafio": d1, "codigo": corpo["codigo"]}).status_code == 401
    d2 = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()["desafio"]
    liberar_codigo(email)
    limite.limpar_falhas(f"op2fa:{_id_do_operador(email)}")
    novo = {"desafio": d2, "codigo": seguranca.totp_agora(e["segredo"])}
    assert cliente.post("/api/console/publico/codigo", json={**novo, "desafio": d1}).status_code == 401
    assert cliente.post("/api/console/publico/codigo", json=novo).status_code == 200
    assert cliente.post("/api/console/publico/codigo", json=novo).status_code == 401
    # Quem já tem o app não recebe segredo novo só com a senha.
    de_novo = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    assert de_novo["segredo"] is None and de_novo["configurar"] is None and de_novo["qrSvg"] is None


def _id_do_operador(email: str) -> int:
    with como_sistema() as s:
        return s.execute(text("select id from operadores where lower(email) = :e"), {"e": email.lower()}).scalar_one()


def test_exigir_2fa_do_console_so_desliga_em_localhost(cliente, monkeypatch):
    op = console(cliente)
    email = f"fora-{uuid.uuid4()}@vantia.tech"
    prov = op.post("/api/console/operadores", {"nome": "Fora", "email": email}).json()["senhaProvisoria"]
    monkeypatch.setenv("VANTIA_CONSOLE_EXIGIR_2FA", "false")
    monkeypatch.setattr(config(), "url_publica", "https://crm.cliente.com.br")
    e = cliente.post("/api/console/publico/entrar", json={"email": email, "senha": prov}).json()
    assert e["token"] is None and e["configurar"]


def test_comando_do_servidor_zera_o_2fa_e_fica_na_auditoria(cliente):
    from vantia.modulos.console import terminal

    op = console(cliente)
    email = f"term-{uuid.uuid4()}@vantia.tech"
    n = op.post("/api/console/operadores", {"nome": "Terminal", "email": email}).json()
    alvo = _operador_pronto(cliente, email, n["senhaProvisoria"])
    terminal.zerar_2fa(email.upper())
    assert alvo.get("/api/console/eu").status_code == 401
    assert cliente.post("/api/console/publico/entrar", json={"email": email, "senha": "senhaDoOperador1"}).json()["configurar"]
    linhas = [i for i in op.get("/api/console/auditoria?acao=OPERADOR_2FA_ZERADA").json()["itens"] if i["alvo"] == f"Terminal ({email})"]
    assert len(linhas) == 1 and linhas[0]["operadorNome"] == "Comando do servidor"
    with pytest.raises(SystemExit):
        terminal.nova_senha("ninguem@vantia.tech")


# ---------------------------------------------------------------- administradores e times (N-22)


def test_gestor_rebaixado_ou_desativado_solta_o_time(conta):
    g, v = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR")
    assert conta.put(f"/api/usuarios/{v.id}", {"gestorId": g.id}).json()["gestorId"] == g.id
    assert conta.put(f"/api/usuarios/{g.id}", {"papel": "VENDEDOR"}).status_code == 200
    assert next(u for u in conta.get("/api/usuarios").json() if u["id"] == v.id)["gestorId"] is None


def test_dois_rebaixamentos_ao_mesmo_tempo_nao_deixam_a_empresa_sem_admin(conta):
    """N-22: a contagem de administradores não travava as linhas; duas mudanças simultâneas passavam as duas."""
    b = conta.novo_usuario("ADMIN")
    resposta = {}

    def rebaixar_b():
        resposta["r"] = conta.put(f"/api/usuarios/{b.id}", {"papel": "VENDEDOR"})

    # Uma transação em andamento já rebaixou o primeiro administrador (ainda sem confirmar).
    with transacao(conta.empresa_id) as s:
        s.execute(text("update usuarios set papel = 'VENDEDOR' where id = :i"), {"i": conta.usuario_id})
        t = threading.Thread(target=rebaixar_b)
        t.start()
        time.sleep(1.0)
        assert "r" not in resposta, "o segundo rebaixamento tinha de esperar a trava dos administradores"
    t.join(timeout=20)
    assert resposta["r"].status_code == 400 and "pelo menos um administrador" in resposta["r"].json()["erro"]
    with como_sistema() as s:
        admins = s.execute(text("select count(*) from usuarios where empresa_id = :e and papel = 'ADMIN' and ativo"),
                           {"e": conta.empresa_id}).scalar_one()
    assert admins == 1
