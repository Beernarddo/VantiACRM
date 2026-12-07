"""O isolamento entre empresas é do banco. Estes testes não passam pela API de propósito:
provam que, mesmo com uma consulta SEM filtro, uma empresa não lê nem grava dado de outra."""
from sqlalchemy import create_engine, text

from vantia.config import config
from vantia.nucleo.db import NENHUMA, SISTEMA, transacao

# Tabelas sem empresa_id, conferidas uma a uma: são da plataforma ou filhas de uma tabela isolada.
SEM_EMPRESA = {"migracoes", "planos", "operadores", "plataforma_config", "senha_tokens", "modulo_precos", "chat_membros"}


def test_toda_tabela_de_cliente_tem_isolamento(app):
    eng = create_engine(config().db_url_admin)
    with eng.connect() as c:
        sem = {r[0] for r in c.execute(text(
            "select relname from pg_class where relkind = 'r' and relnamespace = 'public'::regnamespace and not relrowsecurity"))}
    assert sem == SEM_EMPRESA, f"Tabela nova sem isolamento (faltou select vantia_isolar): {sem - SEM_EMPRESA}"


def test_api_nao_e_dona_das_tabelas(app):
    with transacao(SISTEMA) as s:
        assert s.execute(text("select current_user")).scalar_one() == "vantia_app"
        assert not s.execute(text("select rolsuper or rolbypassrls from pg_roles where rolname = current_user")).scalar_one()


def test_consulta_sem_filtro_so_ve_a_propria_empresa(nova_conta):
    a, b = nova_conta(), nova_conta()
    with transacao(a.empresa_id) as s:
        assert {r[0] for r in s.execute(text("select empresa_id from usuarios"))} == {a.empresa_id}
        assert [r[0] for r in s.execute(text("select id from empresas"))] == [a.empresa_id]
        # Alterar ou apagar o que é da outra não atinge nenhuma linha.
        assert s.execute(text("update usuarios set nome = 'invadido' where empresa_id = :b"), {"b": b.empresa_id}).rowcount == 0
        assert s.execute(text("delete from funil_etapas where empresa_id = :b"), {"b": b.empresa_id}).rowcount == 0
    with transacao(NENHUMA) as s:
        assert s.execute(text("select count(*) from usuarios")).scalar_one() == 0
    with transacao(SISTEMA) as s:
        assert s.execute(text("select count(distinct empresa_id) from usuarios")).scalar_one() >= 2


def test_nao_grava_na_empresa_dos_outros(nova_conta):
    import pytest
    from sqlalchemy.exc import DBAPIError

    a, b = nova_conta(), nova_conta()
    with pytest.raises(DBAPIError):
        with transacao(a.empresa_id) as s:
            s.execute(text("insert into funil_etapas (empresa_id, nome, ordem, probabilidade) values (:b, 'Invasão', 99, 0)"),
                      {"b": b.empresa_id})
