"""Migrações do banco, no mesmo espírito do Flyway usado antes.

- Cada mudança é um arquivo novo em api/migracoes: V<numero>__<descricao>.sql ou .py (com `def migrar(con)`;
  use `executar(con, sql)` daqui para SQL puro).
- Roda em ordem de número, uma vez só; o que já rodou fica anotado na tabela `migracoes`.
- NUNCA edite uma migração que já rodou: crie outra.
- Toda tabela nova de dados de cliente tem empresa_id e chama `select vantia_isolar('tabela')`
  (cria a política de isolamento por empresa). O teste test_isolamento confere que nenhuma ficou de fora.

Roda com o papel DONO do banco (VANTIA_DB_ADMIN_SENHA / VANTIA_DB_URL_ADMIN), num processo à parte
que termina: o serviço "migrar" do docker-compose (`python -m vantia.migrar`). A API e o trabalhador
usam o papel vantia_app, só sobem depois que este termina bem e NÃO recebem a senha do dono.

Ao final, a senha do papel vantia_app é igualada a VANTIA_DB_APP_SENHA (a migração V25 só a define
uma vez): trocar a senha no .env e subir de novo basta.
"""
from __future__ import annotations

import importlib.util
import logging
import re
import sys
import time
from pathlib import Path

from sqlalchemy import create_engine, text

from vantia.config import config, url_do_dono

log = logging.getLogger("vantia.migrar")
PASTA = Path(__file__).resolve().parent.parent / "migracoes"
_NOME = re.compile(r"^V(\d+)__(.+)\.(sql|py)$")


def executar(con, sql: str) -> None:
    """Roda SQL puro (um ou vários comandos), sem tratar "%" nem ":" como parâmetro."""
    cur = con.connection.cursor()
    try:
        cur.execute(sql)
    finally:
        cur.close()


def pendentes(con) -> list[tuple[int, Path]]:
    con.execute(text("create table if not exists migracoes (versao int primary key, nome varchar(200) not null, aplicada_em timestamp not null)"))
    feitas = {r[0] for r in con.execute(text("select versao from migracoes"))}
    achadas = []
    for arq in PASTA.iterdir():
        m = _NOME.match(arq.name)
        if m and int(m.group(1)) not in feitas:
            achadas.append((int(m.group(1)), arq))
    return sorted(achadas)


def _esperar_banco(engine, tentativas: int = 30) -> None:
    for i in range(tentativas):
        try:
            with engine.connect() as c:
                c.execute(text("select 1"))
            return
        except Exception as e:  # noqa: BLE001
            if i == tentativas - 1:
                raise
            log.info("Banco ainda não respondeu (%s). Tentando de novo...", type(e).__name__)
            time.sleep(2)


def migrar() -> int:
    engine = create_engine(url_do_dono())
    _esperar_banco(engine)
    feitas = 0
    # Uma trava no banco: duas réplicas da API subindo juntas não rodam a mesma migração.
    with engine.connect() as trava:
        trava.execute(text("select pg_advisory_lock(727001)"))
        try:
            with engine.begin() as con:
                fila = pendentes(con)
            for versao, arq in fila:
                with engine.begin() as con:  # cada migração na sua transação: ou entra inteira, ou não entra
                    log.info("Aplicando %s", arq.name)
                    if arq.suffix == ".sql":
                        executar(con, arq.read_text(encoding="utf-8"))
                    else:
                        spec = importlib.util.spec_from_file_location(arq.stem, arq)
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        mod.migrar(con)
                    con.execute(text("insert into migracoes (versao, nome, aplicada_em) values (:v, :n, now())"),
                                {"v": versao, "n": arq.name})
                    feitas += 1
            _acertar_senha_da_api(engine)
        finally:
            trava.execute(text("select pg_advisory_unlock(727001)"))
    engine.dispose()
    log.info("Banco em dia (%d migração(ões) aplicada(s) agora).", feitas)
    return feitas


def _acertar_senha_da_api(engine) -> None:
    """O papel vantia_app (criado na V25) fica com a senha de VANTIA_DB_APP_SENHA a cada subida."""
    senha = config().db_app_senha
    if not senha:
        return  # quem informou a URL inteira (VANTIA_DB_URL) cuida da senha por fora
    with engine.begin() as con:
        if con.execute(text("select 1 from pg_roles where rolname = 'vantia_app'")).first() is not None:
            executar(con, "alter role vantia_app login password '" + senha.replace("'", "''") + "'")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    migrar()
