"""Trabalhador: o que roda fora das requisições. Mesmo código da API, outro processo
(`python -m vantia.trabalhador`).

- Webhooks: ouve o banco (NOTIFY) e entrega na hora; a cada 20 s confere a fila de novo (novas
  tentativas, e o que chegou enquanto estava desconectado).
- Rotinas com hora marcada (as mesmas do sistema anterior):
    a cada minuto ........ lembretes de tarefa no celular  (push.servico.lembrar_tarefas)
    minuto 5 de cada hora  teste grátis: avisa e suspende  (console.servico.verificar_testes)
    minuto 7 de cada hora  automações por tempo            (automacao.servico.rodar_todas)
    minuto 15 de cada hora buscas no sistema do cliente    (conexao.servico.rodar_automaticas)
    03:30 ................ limpa eventos com mais de 30 dias
  Cada rotina abre a própria transação e uma falha não derruba as outras.

Pode haver mais de um trabalhador: a fila usa travas do banco e as rotinas com hora marcada usam
uma trava por rotina (pg_try_advisory_lock), então só um roda cada uma.
"""
from __future__ import annotations

import datetime as dt
import importlib
import logging
import select
import sys
import time

import psycopg
from sqlalchemy import text

from vantia.config import config, dsn_psycopg
from vantia.modulos.webhooks import servico as webhooks
from vantia.nucleo.db import engine
from vantia.nucleo.eventos import CANAL

log = logging.getLogger("vantia.trabalhador")

# (nome, módulo, função, quando(datetime) -> bool, número da trava)
ROTINAS = [
    ("lembretes de tarefa", "vantia.modulos.push.servico", "lembrar_tarefas", lambda a: True, 727101),
    ("teste grátis", "vantia.modulos.console.servico", "verificar_testes", lambda a: a.minute == 5, 727102),
    ("automações por tempo", "vantia.modulos.automacao.servico", "rodar_todas", lambda a: a.minute == 7, 727103),
    ("buscas nas conexões", "vantia.modulos.conexao.servico", "rodar_automaticas", lambda a: a.minute == 15, 727105),
    ("limpeza de eventos", "vantia.modulos.webhooks.servico", "limpar_antigos", lambda a: a.hour == 3 and a.minute == 30, 727104),
]


def _rodar_rotinas(agora: dt.datetime) -> None:
    for nome, modulo, funcao, quando, trava in ROTINAS:
        if not quando(agora):
            continue
        try:
            with engine().connect() as con:
                if not con.execute(text("select pg_try_advisory_lock(:t)"), {"t": trava}).scalar_one():
                    continue  # outro trabalhador está rodando esta
                try:
                    getattr(importlib.import_module(modulo), funcao)()
                finally:
                    con.execute(text("select pg_advisory_unlock(:t)"), {"t": trava})
        except ModuleNotFoundError:
            log.debug("Rotina '%s' ainda não existe neste código", nome)
        except Exception:  # noqa: BLE001
            log.exception("Rotina '%s' falhou", nome)


def _webhooks() -> None:
    try:
        webhooks.enfileirar_novos()
        while webhooks.entregar_pendentes() >= 50:
            pass
    except Exception:  # noqa: BLE001
        log.exception("Fila de webhooks falhou")


def rodar() -> None:
    dsn = dsn_psycopg()
    ultimo_minuto = None
    while True:
        try:
            with psycopg.connect(dsn, autocommit=True) as con:
                con.execute(f"listen {CANAL}")
                log.info("Trabalhador no ar")
                _webhooks()
                while True:
                    # Acorda com evento novo ou a cada 20 s.
                    pronto, _, _ = select.select([con.fileno()], [], [], 20)
                    if pronto:
                        for _ in con.notifies(timeout=0.05):
                            pass
                    _webhooks()
                    agora = dt.datetime.now().replace(second=0, microsecond=0)
                    if agora != ultimo_minuto:
                        ultimo_minuto = agora
                        _rodar_rotinas(agora)
        except KeyboardInterrupt:
            return
        except Exception:  # noqa: BLE001
            log.exception("Trabalhador perdeu o banco; tentando de novo em 5 s")
            time.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", stream=sys.stdout)
    rodar()
