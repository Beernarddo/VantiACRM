"""Eventos: a porta de saída do Vantia para outros sistemas e para a tela em tempo real.

Um módulo chama `publicar("lead.criado", {...})` dentro da transação da rota. O evento é gravado na
tabela `eventos` NA MESMA TRANSAÇÃO do dado (se a gravação for desfeita, o evento some junto) e o
PostgreSQL avisa os ouvintes (NOTIFY) quando a transação confirma. A partir daí:

- o WebSocket (/ws) entrega a quem está conectado (vantia/tempo_real.py);
- o trabalhador entrega aos webhooks cadastrados (vantia/trabalhador.py);
- qualquer integração pode reler pelo id (GET /api/integracao/v1/eventos?desde=).

Regras para publicar:
- `tipo` tem de estar no CATALOGO abaixo (acrescente lá ao criar um evento novo: é a documentação).
- `dados` é um dict pequeno e estável, em camelCase, com o `id` do registro e os campos que um
  integrador precisa para decidir o que fazer. Nunca coloque segredos nem senha.
- `responsavel_id`: dono do registro. Vendedor só recebe pelo WebSocket os eventos do que é dele.
- `usuarios`: lista fechada de quem recebe (avisos pessoais, chat). Não vai para webhooks.
"""
from __future__ import annotations

import datetime as dt
import fnmatch
import json
import logging

from sqlalchemy import text

from vantia.nucleo.db import db, empresa_atual
from vantia.nucleo.rotas import _padrao

log = logging.getLogger("vantia.eventos")
CANAL = "vantia_eventos"

CATALOGO: dict[str, str] = {
    # leads
    "lead.criado": "Lead cadastrado (tela, importação ou integração).",
    "lead.atualizado": "Dados ou status do lead mudaram.",
    "lead.convertido": "Lead virou oportunidade.",
    "lead.excluido": "Lead excluído.",
    # oportunidades
    "oportunidade.criada": "Oportunidade criada.",
    "oportunidade.atualizada": "Dados da oportunidade mudaram.",
    "oportunidade.etapa_mudou": "Oportunidade mudou de etapa no funil.",
    "oportunidade.ganha": "Oportunidade marcada como ganha.",
    "oportunidade.perdida": "Oportunidade marcada como perdida (com motivo).",
    "oportunidade.reaberta": "Oportunidade ganha/perdida voltou a ficar aberta.",
    "oportunidade.excluida": "Oportunidade excluída.",
    # base
    "organizacao.criada": "Empresa cliente (organização) cadastrada.",
    "organizacao.atualizada": "Dados da organização mudaram.",
    "organizacao.excluida": "Organização excluída.",
    "contato.criado": "Contato cadastrado.",
    "contato.atualizado": "Dados do contato mudaram.",
    "contato.excluido": "Contato excluído.",
    "contrato.criado": "Contrato do cliente cadastrado (tela ou integração).",
    "contrato.atualizado": "Dados do contrato mudaram (valor, prazo, renovação, reativação).",
    "contrato.encerrado": "Contrato encerrado ou cancelado.",
    "faturamento.lancado": "Faturamento de um cliente num mês lançado ou corrigido (um evento por cliente e mês, com o total).",
    # trabalho
    "atividade.criada": "Atividade (tarefa, reunião, ligação, e-mail, WhatsApp, nota) criada.",
    "atividade.concluida": "Atividade concluída.",
    "atividade.excluida": "Atividade excluída.",
    "proposta.criada": "Proposta criada.",
    "proposta.atualizada": "Proposta alterada (itens, status, aprovação).",
    "relacionamento.contato_registrado": "Contato de relacionamento (pós-venda) registrado na carteira.",
    # conversas
    "mensagem.recebida": "Mensagem de cliente recebida (WhatsApp e outros canais).",
    "mensagem.enviada": "Mensagem enviada a um cliente.",
    "chat.mensagem": "Mensagem no chat interno da equipe.",
    "notificacao.criada": "Aviso para uma pessoa da equipe.",
    # lojas
    "pedido.recebido": "Pedido recebido de uma loja virtual.",
    # conta
    "usuario.criado": "Usuário criado na conta.",
    "usuario.atualizado": "Usuário alterado (papel, ativo, equipe).",
    "teste.ping": "Evento de teste disparado pela tela de integrações.",
}


def publicar(tipo: str, dados: dict, *, responsavel_id: int | None = None, usuarios: list[int] | None = None) -> None:
    """Grava o evento na transação atual. Nunca derruba a operação principal por causa do evento."""
    if tipo not in CATALOGO:
        log.warning("Evento '%s' fora do catálogo (acrescente em vantia/nucleo/eventos.py)", tipo)
    empresa = empresa_atual()
    if empresa <= 0:
        empresa = dados.get("empresaId") or 0
        if empresa <= 0:
            log.warning("Evento '%s' sem empresa: ignorado", tipo)
            return
    try:
        with db().begin_nested():  # se falhar, desfaz só o evento
            eid = db().execute(text(
                "insert into eventos (empresa_id, tipo, dados, responsavel_id, usuarios, criado_em) "
                "values (:e, :t, cast(:d as jsonb), :r, :u, :c) returning id"),
                {"e": empresa, "t": tipo, "d": json.dumps(dados, default=_padrao, ensure_ascii=False),
                 "r": responsavel_id, "u": usuarios, "c": dt.datetime.now()}).scalar_one()
            db().execute(text("select pg_notify(:canal, :p)"), {"canal": CANAL, "p": f"{eid}:{empresa}"})
    except Exception:  # noqa: BLE001
        log.exception("Não publicou o evento %s", tipo)


def casa(tipo: str, padroes: list[str] | None) -> bool:
    """O tipo casa com algum padrão? Aceita curinga: "*", "lead.*". Lista vazia/None = tudo."""
    if not padroes:
        return True
    return any(fnmatch.fnmatchcase(tipo, p.strip()) for p in padroes if p.strip())


def como_envelope(linha) -> dict:
    """Formato único do evento para WebSocket, webhook e consulta."""
    return {"id": linha["id"], "evento": linha["tipo"], "em": linha["criado_em"].isoformat(),
            "empresaId": linha["empresa_id"], "dados": linha["dados"]}
