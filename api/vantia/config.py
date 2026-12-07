"""Configuração: tudo vem de variáveis de ambiente (ver .env.example na raiz)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VANTIA_", extra="ignore")

    # Banco. A API usa o papel "vantia_app" (sem poder de dono: o isolamento por empresa do
    # PostgreSQL vale para ele). As migrações usam o papel dono (db_url_admin).
    # Informe as partes (o normal, no Docker) ou a URL inteira em VANTIA_DB_URL / VANTIA_DB_URL_ADMIN.
    db_host: str = "db"
    db_porta: int = 5432
    db_nome: str = "vantia"
    db_admin_usuario: str = "vantia"
    db_admin_senha: str = "vantia"
    db_app_senha: str = "vantia_app"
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


@lru_cache
def config() -> Config:
    c = Config()
    if not c.db_url:
        c.db_url = _url(c, "vantia_app", c.db_app_senha)
    if not c.db_url_admin:
        c.db_url_admin = _url(c, c.db_admin_usuario, c.db_admin_senha)
    if len(c.jwt_secret.encode()) < 32:
        raise RuntimeError("VANTIA_JWT_SECRET precisa ter pelo menos 32 caracteres")
    if len(c.cofre_chave) < 16:
        raise RuntimeError("VANTIA_COFRE_CHAVE precisa ter pelo menos 16 caracteres")
    return c
