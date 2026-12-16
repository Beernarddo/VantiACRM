"""Base dos testes: sobem a API de verdade (TestClient) contra um PostgreSQL de verdade.

Rodar (com o `db` do docker compose no ar):

    docker compose run --rm --no-deps -e VANTIA_DB_NOME=vantia_teste migrar pytest -q

(O serviço é o "migrar", não o "api": os testes recriam o banco e rodam as migrações, e só o "migrar"
recebe a senha do dono do banco. A API e o trabalhador rodam sem ela.)

O banco `vantia_teste` é recriado do zero a cada rodada (nunca aponte para o banco de uso).
Cada teste cria as próprias contas com e-mails únicos, então os testes não dependem um do outro.
"""
from __future__ import annotations

import itertools
import os
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

os.environ.setdefault("VANTIA_JWT_SECRET", "teste-apenas-0123456789abcdef0123456789abcdef")
os.environ.setdefault("VANTIA_COFRE_CHAVE", "teste-apenas-cofre-0123456789")
os.environ.setdefault("VANTIA_DB_NOME", "vantia_teste")
os.environ.setdefault("VANTIA_WEBHOOK_REDE_INTERNA", "1")
os.environ["VANTIA_LIMITE_TENTATIVAS"] = "true"  # o .env local pode desligar a trava; nos testes ela vale
os.environ["VANTIA_TESTE_DIAS"] = os.environ.get("VANTIA_TESTE_DIAS_NOS_TESTES", "14")
os.environ["VANTIA_URL_PUBLICA"] = "http://localhost:8091"  # as chaves "só em localhost" valem nos testes
os.environ.setdefault("VANTIA_BCRYPT_CUSTO", "10")  # o menor aceito: os testes criam centenas de senhas
os.environ["VANTIA_CONSOLE_EXIGIR_2FA"] = "true"  # o .env local pode desligar; os testes exigem

# O comando "pytest" (sem "python -m") põe só esta pasta no caminho de importação: falta a da API.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from vantia.config import config  # noqa: E402

_n = itertools.count(1)
SENHA = "senha-forte-123"


def _recriar_banco() -> None:
    assert config().db_url_admin, ('Falta a senha do dono do banco: rode os testes pelo serviço "migrar" '
                                   "(docker compose run --rm --no-deps -e VANTIA_DB_NOME=vantia_teste migrar pytest -q)")
    url = make_url(config().db_url_admin)
    assert url.database != "vantia", "Os testes apagam o banco: use VANTIA_DB_NOME=vantia_teste"
    adm = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with adm.connect() as c:
        c.execute(text(f'drop database if exists "{url.database}" with (force)'))
        c.execute(text(f'create database "{url.database}"'))
    adm.dispose()


@pytest.fixture(scope="session")
def app():
    _recriar_banco()
    from vantia.migrar import migrar

    migrar()
    from vantia.main import app as a

    return a


@pytest.fixture()
def cliente(app):
    """Cliente HTTP sem login."""
    from fastapi.testclient import TestClient

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


class Conta:
    """Uma empresa cliente recém-criada, com o administrador logado."""

    def __init__(self, cliente, nome_empresa: str | None = None):
        n = next(_n)
        self.c = cliente
        self.email = f"admin{n}@teste{n}.com.br"
        self.empresa = nome_empresa or f"Empresa {n}"
        r = cliente.post("/api/publico/cadastro", json={"empresa": self.empresa, "nome": f"Admin {n}",
                                                         "email": self.email, "senha": SENHA})
        assert r.status_code == 200, r.text
        self.token = r.json()["token"]
        self.eu = self.get("/api/eu").json()
        self.empresa_id = self.eu["empresa"]["id"]
        self.usuario_id = self.eu["usuario"]["id"]

    @property
    def h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, url, **kw):
        return self.c.get(url, headers=self.h, **kw)

    def post(self, url, json=None, **kw):
        return self.c.post(url, headers=self.h, json={} if json is None and "files" not in kw and "data" not in kw else json, **kw)

    def put(self, url, json=None, **kw):
        return self.c.put(url, headers=self.h, json=json, **kw)

    def delete(self, url, **kw):
        return self.c.delete(url, headers=self.h, **kw)

    def novo_usuario(self, papel: str = "VENDEDOR", nome: str | None = None) -> "Pessoa":
        """Cria um usuário na conta, troca a senha provisória e devolve ele logado."""
        n = next(_n)
        email = f"pessoa{n}@teste{n}.com.br"
        r = self.post("/api/usuarios", {"nome": nome or f"Pessoa {n}", "email": email, "papel": papel})
        assert r.status_code == 201, r.text
        provisoria = r.json()["senhaProvisoria"]
        t = self.c.post("/api/publico/entrar", json={"email": email, "senha": provisoria}).json()["token"]
        r = self.c.put("/api/eu/senha", headers={"Authorization": f"Bearer {t}"}, json={"atual": provisoria, "nova": SENHA})
        assert r.status_code == 200, r.text
        t = self.c.post("/api/publico/entrar", json={"email": email, "senha": SENHA}).json()["token"]
        return Pessoa(self.c, t, r_id := self.c.get("/api/eu", headers={"Authorization": f"Bearer {t}"}).json()["usuario"]["id"], email)

    def suporte(self) -> "Pessoa":
        """Sessão de suporte da Vantia na conta (abre o que só a Vantia configura: personalização,
        campos, auditoria...). É o que o Console faz em "entrar como", sem depender do módulo dele."""
        from vantia.modulos.auth.servico import entrar_como_suporte

        t = entrar_como_suporte(self.empresa_id, operador_de_suporte(), "Suporte Teste")["token"]
        return Pessoa(self.c, t, self.usuario_id, self.email)


def operador_de_suporte() -> int:
    """Id de um operador ativo do Console: a sessão de suporte só vale enquanto quem a abriu está ativo."""
    from vantia.nucleo.db import como_sistema

    with como_sistema() as s:
        i = s.execute(text("select id from operadores where email = 'suporte-teste@teste.com'")).scalar()
        if i is None:
            i = s.execute(text("insert into operadores (nome, email, senha_hash, criado_em) "
                               "values ('Suporte Teste', 'suporte-teste@teste.com', 'x', now()) returning id")).scalar_one()
    return i


class Pessoa:
    def __init__(self, cliente, token: str, id_: int, email: str):
        self.c, self.token, self.id, self.email = cliente, token, id_, email

    @property
    def h(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    def get(self, url, **kw):
        return self.c.get(url, headers=self.h, **kw)

    def post(self, url, json=None, **kw):
        return self.c.post(url, headers=self.h, json={} if json is None else json, **kw)

    def put(self, url, json=None, **kw):
        return self.c.put(url, headers=self.h, json=json, **kw)

    def delete(self, url, **kw):
        return self.c.delete(url, headers=self.h, **kw)


@pytest.fixture()
def conta(cliente) -> Conta:
    return Conta(cliente)


@pytest.fixture()
def nova_conta(cliente):
    """Fábrica: `a, b = nova_conta(), nova_conta()` para testar isolamento entre empresas."""
    return lambda nome=None: Conta(cliente, nome)
