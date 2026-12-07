"""Isolamento entre empresas imposto pelo PostgreSQL (segurança por linha, RLS).

Antes, quem filtrava por empresa era o Hibernate. Agora é o banco: a API conecta com o papel
`vantia_app`, que não é dono das tabelas, e toda tabela com empresa_id só mostra/aceita linhas da
empresa da transação (parâmetro vantia.empresa; 0 = sistema, enxerga todas).
"""
from vantia.config import config
from vantia.migrar import executar


def migrar(con):
    senha = config().db_app_senha.replace("'", "''")
    executar(con, f"""
        do $$ begin
            if not exists (select 1 from pg_roles where rolname = 'vantia_app') then
                create role vantia_app login password '{senha}';
            else
                alter role vantia_app login password '{senha}';
            end if;
        end $$;
    """)
    executar(con, """
        -- Empresa da transação: -1 (nenhuma) quando ninguém definiu.
        create or replace function vantia_empresa() returns bigint language sql stable as $$
            select coalesce(nullif(current_setting('vantia.empresa', true), '')::bigint, -1)
        $$;

        -- Liga o isolamento numa tabela que tem empresa_id. Toda migração que cria tabela de cliente chama isto.
        create or replace function vantia_isolar(tabela text) returns void language plpgsql as $$
        begin
            execute format('alter table %I enable row level security', tabela);
            execute format('drop policy if exists empresa on %I', tabela);
            execute format(
                'create policy empresa on %I using (vantia_empresa() = 0 or empresa_id = vantia_empresa()) '
                'with check (vantia_empresa() = 0 or empresa_id = vantia_empresa())', tabela);
        end $$;

        do $$ declare t text; begin
            for t in select c.table_name from information_schema.columns c
                     join information_schema.tables tb on tb.table_name = c.table_name and tb.table_schema = c.table_schema
                     where c.table_schema = 'public' and c.column_name = 'empresa_id' and tb.table_type = 'BASE TABLE'
            loop
                perform vantia_isolar(t);
            end loop;
        end $$;

        grant usage on schema public to vantia_app;
        grant select, insert, update, delete on all tables in schema public to vantia_app;
        grant usage, select on all sequences in schema public to vantia_app;
        alter default privileges in schema public grant select, insert, update, delete on tables to vantia_app;
        alter default privileges in schema public grant usage, select on sequences to vantia_app;
        -- A API nunca mexe no controle de migrações.
        revoke all on migracoes from vantia_app;
    """)
