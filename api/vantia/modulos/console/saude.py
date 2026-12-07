"""Como cada conta está: uso (quem entrou, o que foi lançado), passos da implantação, integrações com
problema e o nível de risco de cancelar. Consultas agrupadas por empresa (uma por tabela, não por conta).

Precisa de uma transação como SISTEMA aberta (as contagens são de todas as empresas).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import text

from vantia.nucleo.comum import agora
from vantia.nucleo.db import db

# Sem ninguém entrar há tantos dias a conta vira risco; metade disso já pede atenção.
DIAS_RISCO = 10
DIAS_ATENCAO = 5
# Depois disso a implantação incompleta conta como parada.
DIAS_IMPLANTACAO = 14

BOA, ATENCAO, RISCO, SUSPENSA = "BOA", "ATENCAO", "RISCO", "SUSPENSA"


@dataclass(frozen=True)
class Base:
    """O que a conta é, para decidir os passos e o risco."""

    id: int
    ativa: bool
    criado_em: dt.datetime
    ultimo_acesso: dt.datetime | None
    modulos: tuple[str, ...]
    limite_usuarios: int | None
    teste_ate: dt.date | None


def _contar(sql: str, **p) -> dict[int, int]:
    return {x[0]: x[1] for x in db().execute(text(sql), p)}


def calcular(contas: list[Base]) -> dict[int, dict]:
    """Saúde de cada conta, por id: {nivel, motivos, usuariosAtivos7, usuariosAtivos30, oportunidades30,
    mensagens30, passosFeitos, passosTotal, passos, whatsappConectado, whatsappFalhas7, lojas, lojasErros7}."""
    momento = agora()
    hoje = momento.date()
    d7, d30 = momento - dt.timedelta(days=7), momento - dt.timedelta(days=30)
    ativos7 = _contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso >= :d group by empresa_id", d=d7)
    ativos30 = _contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso >= :d group by empresa_id", d=d30)
    usuarios = _contar("select empresa_id, count(*) from usuarios where ativo = true group by empresa_id")
    entraram = _contar("select empresa_id, count(*) from usuarios where ativo = true and ultimo_acesso is not null group by empresa_id")
    ops = _contar("select empresa_id, count(*) from oportunidades group by empresa_id")
    ops30 = _contar("select empresa_id, count(*) from oportunidades where criado_em >= :d group by empresa_id", d=d30)
    orgs = _contar("select empresa_id, count(*) from organizacoes group by empresa_id")
    contatos = _contar("select empresa_id, count(*) from contatos group by empresa_id")
    msgs30 = _contar("select empresa_id, count(*) from mensagens where criado_em >= :d group by empresa_id", d=d30)
    falhas7 = _contar("select empresa_id, count(*) from mensagens where canal = 'WHATSAPP' and status = 'FALHOU' "
                      "and criado_em >= :d group by empresa_id", d=d7)
    whats = _contar("select empresa_id, count(*) from canais where tipo = 'WHATSAPP' and ativo = true group by empresa_id")
    lojas = _contar("select empresa_id, count(*) from lojas where ativo = true group by empresa_id")
    lojas_erro = _contar("select empresa_id, count(*) from loja_eventos where resultado = 'ERRO' and recebido_em >= :d "
                         "group by empresa_id", d=d7)
    com_documento = set(db().execute(text("select id from empresas where documento is not null and documento <> ''")).scalars())

    r: dict[int, dict] = {}
    for b in contas:
        i = b.id
        passos = [_passo("empresa", "Dados da empresa (CNPJ)", i in com_documento)]
        if b.limite_usuarios is None or b.limite_usuarios > 1:
            passos.append(_passo("equipe", "Equipe convidada", usuarios.get(i, 0) >= 2))
            passos.append(_passo("entraram", "Equipe já entrou", entraram.get(i, 0) >= 2))
        passos.append(_passo("clientes", "Clientes cadastrados", orgs.get(i, 0) + contatos.get(i, 0) > 0))
        passos.append(_passo("oportunidade", "Primeira oportunidade lançada", ops.get(i, 0) > 0))
        tem_whats = "whatsapp" in b.modulos
        if tem_whats:
            passos.append(_passo("whatsapp", "WhatsApp conectado", whats.get(i, 0) > 0))
        if "lojas" in b.modulos:
            passos.append(_passo("lojas", "Loja virtual conectada", lojas.get(i, 0) > 0))
        feitos = sum(1 for p in passos if p["feito"])

        risco: list[str] = []
        atencao: list[str] = []
        idade = (hoje - b.criado_em.date()).days
        if b.ativa:
            if b.ultimo_acesso is None:
                if idade > 3:
                    risco.append(f"Ninguém entrou ainda (conta criada há {idade} dias)")
            else:
                parado = (hoje - b.ultimo_acesso.date()).days
                if parado >= DIAS_RISCO:
                    risco.append(f"Ninguém entra há {parado} dias")
                elif parado >= DIAS_ATENCAO:
                    atencao.append(f"Sem acesso há {parado} dias")
            if idade > DIAS_IMPLANTACAO and feitos < len(passos):
                m = f"Implantação parada: {feitos} de {len(passos)} passos"
                (risco if feitos * 2 < len(passos) else atencao).append(m)
            f = falhas7.get(i, 0)
            if f > 0:
                atencao.append(f"{f} mensagem(ns) de WhatsApp falharam na semana")
            le = lojas_erro.get(i, 0)
            if le > 0:
                atencao.append(f"Loja virtual: {le} pedido(s) com erro na semana")
            if b.teste_ate is not None:
                faltam = (b.teste_ate - hoje).days
                if faltam <= 3:
                    atencao.append("Teste grátis acaba hoje" if faltam <= 0 else f"Teste grátis acaba em {faltam} dia(s)")
        nivel = SUSPENSA if not b.ativa else RISCO if risco else ATENCAO if atencao else BOA
        r[i] = {"nivel": nivel, "motivos": risco + atencao, "usuariosAtivos7": ativos7.get(i, 0),
                "usuariosAtivos30": ativos30.get(i, 0), "oportunidades30": ops30.get(i, 0), "mensagens30": msgs30.get(i, 0),
                "passosFeitos": feitos, "passosTotal": len(passos), "passos": passos,
                "whatsappConectado": whats.get(i, 0) > 0 if tem_whats else None, "whatsappFalhas7": falhas7.get(i, 0),
                "lojas": lojas.get(i, 0), "lojasErros7": lojas_erro.get(i, 0)}
    return r


def _passo(chave: str, nome: str, feito: bool) -> dict:
    return {"chave": chave, "nome": nome, "feito": feito}
