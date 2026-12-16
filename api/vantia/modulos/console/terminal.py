"""Comandos do servidor para o acesso de um operador do Console. É o caminho de quem perdeu a senha
ou o celular e não tem outro operador para ajudar, e o ÚNICO jeito de receber a senha provisória do
operador inicial quando VANTIA_CONSOLE_SENHA_INICIAL não foi definida.

Só roda quem tem terminal no servidor (não existe rota para isto):

    docker compose exec api python -m vantia.modulos.console.terminal senha operador@empresa.com
    docker compose exec api python -m vantia.modulos.console.terminal zerar-2fa operador@empresa.com

- senha     : gera uma senha provisória nova e a mostra UMA vez, no seu terminal (ela não vai para o
              log da API nem fica guardada em texto). O Console exige a troca no primeiro acesso.
- zerar-2fa : no próximo login o operador configura o app autenticador de novo.

Os dois encerram as sessões abertas do operador e ficam na auditoria do Console
(quem = "Comando do servidor").
"""
from __future__ import annotations

import sys

from sqlalchemy import text

from vantia.modulos.console import auditoria
from vantia.nucleo import seguranca
from vantia.nucleo.db import como_sistema

_QUEM = "Comando do servidor"


def _operador(s, email: str):
    o = s.execute(text("select id, nome, email, ativo from operadores where lower(email) = :e for update"),
                  {"e": email.strip().lower()}).mappings().first()
    if o is None:
        raise SystemExit(f"Não existe operador com o e-mail {email}.")
    return o


def nova_senha(email: str) -> str:
    """Devolve a senha provisória nova do operador."""
    p = seguranca.senha_provisoria()
    with como_sistema() as s:
        o = _operador(s, email)
        s.execute(text("update operadores set senha_hash = :h, trocar_senha = true, desafio = null, "
                       "sessao_versao = sessao_versao + 1 where id = :i"), {"h": seguranca.hash_senha(p), "i": o["id"]})
        auditoria.registrar(None, _QUEM, "OPERADOR_SENHA", f"{o['nome']} ({o['email']})", "As sessões abertas foram encerradas")
    return p


def zerar_2fa(email: str) -> None:
    with como_sistema() as s:
        o = _operador(s, email)
        s.execute(text("update operadores set totp_ativo = false, totp_segredo = null, totp_ultimo_passo = null, "
                       "desafio = null, sessao_versao = sessao_versao + 1 where id = :i"), {"i": o["id"]})
        auditoria.registrar(None, _QUEM, "OPERADOR_2FA_ZERADA", f"{o['nome']} ({o['email']})", "As sessões abertas foram encerradas")


def main(args: list[str]) -> None:
    if len(args) != 2 or args[0] not in ("senha", "zerar-2fa"):
        raise SystemExit(__doc__)
    if args[0] == "senha":
        p = nova_senha(args[1])
        print(f"Senha provisória de {args[1]} (aparece só agora; o Console pede para trocar no primeiro acesso):\n\n    {p}\n")
    else:
        zerar_2fa(args[1])
        print(f"Pronto: no próximo login {args[1]} configura o app autenticador de novo.")


if __name__ == "__main__":
    main(sys.argv[1:])
