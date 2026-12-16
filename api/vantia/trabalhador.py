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
  Cada rotina abre a própria transação e uma falha não derruba as outras. A hora marcada é "a partir
  de": se a volta do laço atrasar (fila de webhooks lenta) e o minuto exato passar, a rotina roda na
  volta seguinte em vez de esperar a próxima hora (ou o próximo dia).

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

def _a_cada_minuto(a: dt.datetime) -> dt.datetime:
    return a.replace(second=0, microsecond=0)


def _no_minuto(minuto: int):
    """A cada hora, a partir do minuto dado: devolve o horário marcado mais recente (<= agora)."""
    def marcado(a: dt.datetime) -> dt.datetime:
        m = a.replace(minute=minuto, second=0, microsecond=0)
        return m if m <= a else m - dt.timedelta(hours=1)
    return marcado


def _as(hora: int, minuto: int):
    """Uma vez por dia, a partir do horário dado."""
    def marcado(a: dt.datetime) -> dt.datetime:
        m = a.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        return m if m <= a else m - dt.timedelta(days=1)
    return marcado


# (nome, módulo, função, marcado(agora) -> horário marcado mais recente, número da trava)
ROTINAS = [
    ("lembretes de tarefa", "vantia.modulos.push.servico", "lembrar_tarefas", _a_cada_minuto, 727101),
    ("teste grátis", "vantia.modulos.console.servico", "verificar_testes", _no_minuto(5), 727102),
    ("automações por tempo", "vantia.modulos.automacao.servico", "rodar_todas", _no_minuto(7), 727103),
    ("buscas nas conexões", "vantia.modulos.conexao.servico", "rodar_automaticas", _no_minuto(15), 727105),
    ("limpeza de eventos", "vantia.modulos.webhooks.servico", "limpar_antigos", _as(3, 30), 727104),
]
# Último horário marcado já atendido de cada rotina (neste processo).
_atendido: dict[str, dt.datetime] = {}


def _rodar_rotinas(agora: dt.datetime) -> None:
    for nome, modulo, funcao, marcado, trava in ROTINAS:
        vez = marcado(agora)
        if nome not in _atendido:
            # Ao subir, não repete o que era de antes (reiniciar o trabalhador não dispara tudo de novo),
            # a não ser que a hora marcada seja exatamente este minuto.
            _atendido[nome] = vez if vez < agora.replace(second=0, microsecond=0) else vez - dt.timedelta(seconds=1)
        if _atendido[nome] >= vez:
            continue
        _atendido[nome] = vez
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
