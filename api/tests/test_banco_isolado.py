"""O isolamento entre empresas é do banco. Estes testes não passam pela API de propósito:
provam que, mesmo com uma consulta SEM filtro, uma empresa não lê nem grava dado de outra."""
from sqlalchemy import create_engine, text

from vantia.config import config
from vantia.nucleo.db import NENHUMA, SISTEMA, transacao

# Única tabela sem política de linha: o controle das migrações, em que a API nem tem permissão (V25).
# As outras sem empresa_id (planos, operadores, plataforma_config, senha_tokens, modulo_precos,
# chat_membros, console_auditoria) ganharam política própria na V38: ver o teste logo abaixo.
SEM_EMPRESA = {"migracoes"}


def test_toda_tabela_de_cliente_tem_isolamento(app):
    eng = create_engine(config().db_url_admin)
    with eng.connect() as c:
        sem = {r[0] for r in c.execute(text(
            "select relname from pg_class where relkind = 'r' and relnamespace = 'public'::regnamespace and not relrowsecurity"))}
    assert sem == SEM_EMPRESA, f"Tabela nova sem isolamento (faltou select vantia_isolar): {sem - SEM_EMPRESA}"


def test_tabelas_de_plataforma_so_abrem_como_sistema(nova_conta):
    """Auditoria R-15: de dentro de uma empresa, a API não lê operadores do Console nem configuração da
    plataforma, não grava planos e não vê token de senha nem grupo de chat de outra empresa."""
    import pytest
    from sqlalchemy.exc import DBAPIError

    a, b = nova_conta(), nova_conta()
    with transacao(SISTEMA) as s:
        s.execute(text("insert into operadores (nome, email, senha_hash, criado_em) values ('Op', :e, 'x', now())"),
                  {"e": f"op-rls-{a.empresa_id}@vantia.teste"})
        s.execute(text("insert into senha_tokens (usuario_id, hash, expira_em, criado_em) "
                       "values (:u, :h, now() + interval '1 hour', now())"), {"u": b.usuario_id, "h": f"hash-rls-{b.empresa_id}"})
        assert s.execute(text("select count(*) from operadores")).scalar_one() >= 1
        assert s.execute(text("select count(*) from plataforma_config")).scalar_one() >= 1
    for empresa in (a.empresa_id, NENHUMA):
        with transacao(empresa) as s:
            assert s.execute(text("select count(*) from operadores")).scalar_one() == 0
            assert s.execute(text("select count(*) from plataforma_config")).scalar_one() == 0
            assert s.execute(text("select count(*) from senha_tokens")).scalar_one() == 0
            assert s.execute(text("update operadores set ativo = false")).rowcount == 0
            # O plano é lido por todos (a API precisa saber o que a conta contratou), mas só o SISTEMA grava.
            assert s.execute(text("select count(*) from planos")).scalar_one() >= 1
            assert s.execute(text("update planos set preco_mensal = 0")).rowcount == 0
            assert s.execute(text("delete from modulo_precos")).rowcount == 0
    with transacao(b.empresa_id) as s:  # a própria empresa enxerga o token do usuário dela
        assert s.execute(text("select count(*) from senha_tokens")).scalar_one() == 1
    for comando in ("insert into operadores (nome, email, senha_hash, criado_em) values ('X', 'x@x', 'x', now())",
                    "insert into plataforma_config (nome, valor) values ('invasao', '1')",
                    f"insert into senha_tokens (usuario_id, hash, expira_em, criado_em) values ({b.usuario_id}, 'h2', now(), now())"):
        with pytest.raises(DBAPIError):
            with transacao(a.empresa_id) as s:
                s.execute(text(comando))


def test_chat_membros_segue_o_grupo_da_empresa(nova_conta):
    """Auditoria R-15: chat_membros não tem empresa_id; a política olha o grupo (e o usuário) da empresa."""
    import pytest
    from sqlalchemy.exc import DBAPIError

    a, b = nova_conta(), nova_conta()
    with transacao(b.empresa_id) as s:
        grupo = s.execute(text("insert into chat_grupos (empresa_id, nome, criado_por_id, criado_em) "
                               "values (:e, 'Grupo da B', :u, now()) returning id"),
                          {"e": b.empresa_id, "u": b.usuario_id}).scalar_one()
        s.execute(text("insert into chat_membros (grupo_id, usuario_id) values (:g, :u)"), {"g": grupo, "u": b.usuario_id})
        assert s.execute(text("select count(*) from chat_membros")).scalar_one() == 1
    with transacao(a.empresa_id) as s:
        assert s.execute(text("select count(*) from chat_membros")).scalar_one() == 0
        assert s.execute(text("delete from chat_membros")).rowcount == 0
    with pytest.raises(DBAPIError):  # entrar no grupo da outra empresa
        with transacao(a.empresa_id) as s:
            s.execute(text("insert into chat_membros (grupo_id, usuario_id) values (:g, :u)"), {"g": grupo, "u": a.usuario_id})
    with pytest.raises(DBAPIError):  # pôr gente de outra empresa no próprio grupo
        with transacao(b.empresa_id) as s:
            s.execute(text("insert into chat_membros (grupo_id, usuario_id) values (:g, :u)"), {"g": grupo, "u": a.usuario_id})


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
