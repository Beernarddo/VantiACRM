"""Configuração: tudo vem de variáveis de ambiente (ver .env.example na raiz)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VANTIA_", extra="ignore")

    # Banco. A API e o trabalhador usam o papel "vantia_app" (sem poder de dono: o isolamento por
    # empresa do PostgreSQL vale para ele) e NÃO recebem a senha do dono. Só as migrações
    # (`python -m vantia.migrar`, o serviço "migrar" do docker-compose) e os testes usam o dono
    # (db_url_admin / VANTIA_DB_ADMIN_SENHA).
    # Informe as partes (o normal, no Docker) ou a URL inteira em VANTIA_DB_URL / VANTIA_DB_URL_ADMIN.
    db_host: str = "db"
    db_porta: int = 5432
    db_nome: str = "vantia"
    db_admin_usuario: str = "vantia"
    db_admin_senha: str = ""
    db_app_senha: str = ""
    db_url: str = ""
    db_url_admin: str = ""
    db_pool: int = 10

    jwt_secret: str
    jwt_horas: int = 12
    # Cifra os segredos guardados no banco (tokens de WhatsApp, lojas, SMTP, 2FA, webhooks).
    cofre_chave: str
    # Endereço público do sistema (links de "esqueci minha senha", webhooks das lojas e do WhatsApp).
    url_publica: str = "http://localhost:8091"
    # Origens extras liberadas para chamar a API pelo navegador (separadas por vírgula). Vazio = só a própria.
    cors_origens: str = ""
    # VANTIA_DOCS=1 abre /api/docs e /api/openapi.json (o mapa de todas as rotas). Fechado por padrão.
    # (Texto, e não booleano, porque o docker-compose entrega a variável vazia quando ela não existe.)
    docs: str = ""

    @property
    def docs_abertos(self) -> bool:
        return self.docs.strip().lower() in ("1", "true", "sim")

    plataforma_admins: str = ""
    plano_cadastro: str = "Completo"
    teste_dias: int = 14

    email_remetente: str = "nao-responda@vantia.tech"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""

    whatsapp_api: str = "https://graph.facebook.com/v21.0"
    nuvemshop_api: str = "https://api.nuvemshop.com.br/v1"
    push_contato: str = "mailto:suporte@vantia.tech"

    # Pasta dos anexos (volume do Docker).
    arquivos_dir: str = "/dados/arquivos"


def _url(c: Config, usuario: str, senha: str) -> str:
    from sqlalchemy.engine import URL

    return URL.create("postgresql+psycopg", usuario, senha, c.db_host, c.db_porta, c.db_nome).render_as_string(hide_password=False)


def dsn_psycopg() -> str:
    """A conexão da API no formato que o psycopg entende direto (LISTEN/NOTIFY)."""
    from psycopg.conninfo import make_conninfo
    from sqlalchemy.engine import make_url

    u = make_url(config().db_url)
    return make_conninfo(host=u.host, port=u.port or 5432, dbname=u.database, user=u.username, password=u.password)


# Valores que já apareceram no .env.example, em tutoriais ou que são o nome do próprio sistema: quem
# sobe com um deles está com segredo público. A comparação ignora maiúsculas.
_PROIBIDOS = {
    "troque-esta-senha", "troque-esta-outra-senha",
    "troque-por-um-segredo-aleatorio-com-pelo-menos-32-caracteres", "troque-por-outro-segredo-aleatorio",
    "vantia", "vantia_app", "vantia-crm", "postgres", "senha", "password", "secret", "segredo", "changeme", "admin",
}
_TRECHOS_PROIBIDOS = ("troque", "changeme", "change-me", "change_me", "seu-segredo", "sua-senha", "exemplo", "example")
_COMO_GERAR = 'Gere um com: docker run --rm python:3.13-slim python -c "import secrets; print(secrets.token_urlsafe(48))"'


def _exigir_segredo(nome: str, valor: str, minimo: int) -> None:
    """Recusa segredo curto, de exemplo ou adivinhável. A API não sobe com um deles."""
    v = valor.strip().lower()
    if len(valor.encode()) < minimo:
        raise RuntimeError(f"{nome} precisa ter pelo menos {minimo} caracteres. {_COMO_GERAR}")
    if v in _PROIBIDOS or any(t in v for t in _TRECHOS_PROIBIDOS):
        raise RuntimeError(f"{nome} está com o valor de exemplo (ou um valor conhecido). Troque por um segredo seu. {_COMO_GERAR}")
    if len(set(valor)) < 8:
        raise RuntimeError(f"{nome} é fraco demais (poucos caracteres diferentes). {_COMO_GERAR}")


def _exigir_senha_do_banco(nome: str, valor: str) -> None:
    v = valor.strip().lower()
    if len(valor) < 12 or v in _PROIBIDOS or any(t in v for t in _TRECHOS_PROIBIDOS):
        raise RuntimeError(f"{nome} precisa ser uma senha sua, com pelo menos 12 caracteres (não o valor de exemplo).")


@lru_cache
def config() -> Config:
    c = Config()
    if not c.db_url:
        if not c.db_app_senha:
            raise RuntimeError("Defina VANTIA_DB_APP_SENHA (senha do papel vantia_app, o que a API usa no banco).")
        _exigir_senha_do_banco("VANTIA_DB_APP_SENHA", c.db_app_senha)
        c.db_url = _url(c, "vantia_app", c.db_app_senha)
    if not c.db_url_admin and c.db_admin_senha:
        # Só existe onde a senha do dono foi entregue: no serviço "migrar" e nos testes.
        _exigir_senha_do_banco("VANTIA_DB_ADMIN_SENHA", c.db_admin_senha)
        c.db_url_admin = _url(c, c.db_admin_usuario, c.db_admin_senha)
    _exigir_segredo("VANTIA_JWT_SECRET", c.jwt_secret, 32)
    _exigir_segredo("VANTIA_COFRE_CHAVE", c.cofre_chave, 16)
    if c.jwt_secret == c.cofre_chave:
        raise RuntimeError("VANTIA_JWT_SECRET e VANTIA_COFRE_CHAVE não podem ser iguais: gere um segredo para cada.")
    return c


def url_do_dono() -> str:
    """Conexão do DONO do banco, para as migrações. A API e o trabalhador não têm (nem precisam)."""
    u = config().db_url_admin
    if not u:
        raise RuntimeError("Falta a senha do dono do banco (VANTIA_DB_ADMIN_SENHA). Ela só é entregue ao serviço "
                           '"migrar" do docker-compose; a API e o trabalhador rodam sem ela.')
    return u
