"""Usuários: isolamento entre empresas, times, limite do plano, nome e eventos.
(Porte das partes de usuários de IsolamentoEntreEmpresasTest, TimesTest e ConsoleESegurancaTest.)"""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import SENHA
from vantia.modelos import Papel, Usuario
from vantia.modulos.plano import servico as planos
from vantia.nucleo.db import NENHUMA, transacao


def _email(prefixo: str = "x") -> str:
    return f"{prefixo}-{uuid.uuid4()}@teste.com"


def test_empresa_nao_lista_usuarios_de_outra(nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    b.post("/api/usuarios", {"nome": "Vendedor B", "email": _email("vb"), "papel": "VENDEDOR"})
    lista_a = a.get("/api/usuarios").json()
    assert len(lista_a) == 1 and lista_a[0]["email"] == a.email
    assert len(b.get("/api/usuarios").json()) == 2


def test_empresa_nao_altera_usuario_de_outra_pelo_id(cliente, nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    r = a.put(f"/api/usuarios/{b.usuario_id}", {"nome": "Invadido", "ativo": False})
    assert r.status_code == 404 and r.json() == {"erro": "Usuário não encontrado."}
    assert a.post(f"/api/usuarios/{b.usuario_id}/redefinir-senha").status_code == 404
    assert a.delete(f"/api/usuarios/{b.usuario_id}/2fa").status_code == 404
    # Nem como gestor do time de alguém da própria empresa.
    v = a.novo_usuario("VENDEDOR")
    assert a.put(f"/api/usuarios/{v.id}", {"gestorId": b.usuario_id}).status_code == 404

    admin_b = b.get("/api/eu").json()["usuario"]
    assert admin_b["nome"].startswith("Admin") and admin_b["ativo"] is True
    assert cliente.post("/api/publico/entrar", json={"email": b.email, "senha": SENHA}).status_code == 200


def test_consulta_do_modelo_so_ve_a_propria_empresa(nova_conta):
    a, b = nova_conta(), nova_conta()
    with transacao(a.empresa_id) as s:
        assert {u.empresa_id for u in s.query(Usuario)} == {a.empresa_id}
        assert s.get(Usuario, b.usuario_id) is None
    with transacao(NENHUMA) as s:
        assert s.query(Usuario).count() == 0


def test_insert_numa_empresa_nao_aceita_empresa_de_outra(nova_conta):
    a, b = nova_conta(), nova_conta()
    with pytest.raises(DBAPIError):
        with transacao(a.empresa_id) as s:
            s.add(Usuario(nome="Intruso", email=_email("intruso"), senha_hash="hash", papel=Papel.ADMIN, empresa_id=b.empresa_id))
    assert len(b.get("/api/usuarios").json()) == 1


def test_criar_usuario_valida_os_campos(conta):
    base = {"nome": "Novo", "email": _email(), "papel": "VENDEDOR"}
    for campo, valor, msg in [("nome", "", "Informe o nome."), ("nome", "x" * 121, "Nome muito longo."),
                              ("email", None, "Informe o e-mail."), ("email", "a b", "E-mail inválido."),
                              ("papel", None, "Escolha o papel."), ("papel", "CHEFE", "Dados inválidos.")]:
        r = conta.post("/api/usuarios", {**base, campo: valor})
        assert r.status_code == 400 and r.json() == {"erro": msg}, (campo, r.text)
    criado = conta.post("/api/usuarios", {**base, "nome": "  Novo  ", "email": base["email"].upper()})
    assert criado.status_code == 201
    u = criado.json()["usuario"]
    assert u["nome"] == "Novo" and u["email"] == base["email"] and u["papel"] == "VENDEDOR"
    assert u["ativo"] is True and u["gestorId"] is None and u["doisFatores"] is False and u["plataforma"] is False
    assert u["ultimoAcesso"] is None and u["criadoEm"]


def test_gestor_com_time_so_escolhe_gente_do_time(conta):
    gestor = conta.novo_usuario("GESTOR")
    v1, v2, fora = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR"), conta.novo_usuario("VENDEDOR")
    # Sem time definido: o gestor escolhe qualquer pessoa ativa.
    assert len(gestor.get("/api/usuarios/resumo").json()) == 5

    assert conta.put(f"/api/usuarios/{v1.id}", {"gestorId": gestor.id}).json()["gestorId"] == gestor.id
    conta.put(f"/api/usuarios/{v2.id}", {"gestorId": gestor.id})
    r = conta.put(f"/api/usuarios/{fora.id}", {"gestorId": v1.id})
    assert r.status_code == 400 and r.json()["erro"] == "Escolha um gestor ativo para o time."
    assert conta.put(f"/api/usuarios/{gestor.id}", {"gestorId": gestor.id}).json()["erro"] == "A pessoa não pode ser gestora de si mesma."

    # O time é lido do banco a cada requisição (o token do gestor não muda).
    resumo = gestor.get("/api/usuarios/resumo").json()
    assert {u["id"] for u in resumo} == {gestor.id, v1.id, v2.id}
    assert set(resumo[0]) == {"id", "nome"}
    assert [u["id"] for u in v1.get("/api/usuarios/resumo").json()] == [v1.id]
    assert len(conta.get("/api/usuarios/resumo").json()) == 5

    # Desativado some do resumo; tirar do time volta ao normal.
    conta.put(f"/api/usuarios/{v2.id}", {"ativo": False})
    assert {u["id"] for u in gestor.get("/api/usuarios/resumo").json()} == {gestor.id, v1.id}
    assert conta.put(f"/api/usuarios/{v1.id}", {"gestorId": 0}).json()["gestorId"] is None
    conta.put(f"/api/usuarios/{v2.id}", {"gestorId": 0})
    assert len(gestor.get("/api/usuarios/resumo").json()) == 4


def test_limite_de_usuarios_do_plano(conta):
    essencial = next(p["id"] for p in planos.planos() if p["nome"] == "Essencial")
    planos.definir_conta(conta.empresa_id, essencial, None, None)
    empresa = conta.get("/api/eu").json()["empresa"]
    assert empresa["plano"] == "Essencial" and empresa["modulos"] == ["propostas"] and empresa["maxUsuarios"] == 3

    v = conta.novo_usuario("VENDEDOR")
    conta.novo_usuario("VENDEDOR")
    cheio = conta.post("/api/usuarios", {"nome": "Quarto", "email": _email("q"), "papel": "VENDEDOR"})
    assert cheio.status_code == 409 and "até 3" in cheio.json()["erro"]
    # Desativar abre vaga; reativar com a conta cheia não passa.
    conta.put(f"/api/usuarios/{v.id}", {"ativo": False})
    assert conta.post("/api/usuarios", {"nome": "Quarto", "email": _email("q"), "papel": "VENDEDOR"}).status_code == 201
    assert conta.put(f"/api/usuarios/{v.id}", {"ativo": True}).status_code == 409

    # A Vantia libera um módulo avulso e aumenta o limite: vale na hora.
    planos.definir_conta(conta.empresa_id, essencial, ["leads"], 5)
    assert conta.put(f"/api/usuarios/{v.id}", {"ativo": True}).status_code == 200
    empresa = conta.get("/api/eu").json()["empresa"]
    assert empresa["modulos"] == ["leads", "propostas"] and empresa["maxUsuarios"] == 5


def test_alterar_o_proprio_nome(conta):
    assert conta.put("/api/eu", {"nome": " "}).json() == {"erro": "Informe o nome."}
    assert conta.put("/api/eu", {"nome": "x" * 121}).json() == {"erro": "Nome muito longo."}
    assert conta.put("/api/eu", {"nome": "  Maria Admin "}).json()["nome"] == "Maria Admin"
    assert conta.get("/api/eu").json()["usuario"]["nome"] == "Maria Admin"


def test_eventos_e_auditoria_de_usuarios(conta):
    criado = conta.post("/api/usuarios", {"nome": "Eva", "email": _email("eva"), "papel": "VENDEDOR"}).json()["usuario"]
    conta.put(f"/api/usuarios/{criado['id']}", {"papel": "GESTOR", "nome": "Eva Lima"})
    conta.put(f"/api/usuarios/{criado['id']}", {"nome": "Eva Lima"})  # nada muda: sem evento nem registro
    conta.put(f"/api/usuarios/{criado['id']}", {"ativo": False})
    with transacao(conta.empresa_id) as s:
        eventos = s.execute(text("select tipo, dados from eventos where tipo like 'usuario.%' order by id")).all()
    assert [e[0] for e in eventos] == ["usuario.criado", "usuario.atualizado", "usuario.atualizado"]
    assert eventos[0][1] == {"id": criado["id"], "nome": "Eva", "email": criado["email"], "papel": "VENDEDOR", "ativo": True}
    assert eventos[1][1]["papel"] == "GESTOR" and eventos[1][1]["nome"] == "Eva Lima"
    assert eventos[2][1]["ativo"] is False

    aud = conta.suporte().get("/api/auditoria?acao=USUARIO_ALTERADO").json()["itens"]
    assert [i["detalhe"] for i in aud] == ["Eva Lima: desativado", "Eva Lima: papel VENDEDOR → GESTOR, nome"]
    criacao = conta.suporte().get("/api/auditoria?acao=USUARIO_CRIADO").json()["itens"][0]
    assert criacao["detalhe"] == f"Eva ({criado['email']}, VENDEDOR)"
