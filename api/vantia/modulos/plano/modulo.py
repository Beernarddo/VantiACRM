"""Módulos que a Vantia vende (liberados pelo plano ou avulsos). O que fica fora daqui é a base que
todo cliente tem: CRM (buscar e criar oportunidade), visão geral, pipeline, cadastro de clientes e equipe.
prefixos = rotas da API que só funcionam com o módulo liberado.
"""
from __future__ import annotations

import enum


class Modulo(enum.Enum):
    LEADS = ("leads", "Leads e prospecção", "Cadastro de leads, rodízio automático e pontuação.",
             ("/api/leads", "/api/distribuicao"))
    WHATSAPP = ("whatsapp", "WhatsApp e e-mail", "Conversas com clientes pelo WhatsApp oficial e e-mail enviado pelo Vantia.",
                ("/api/canais", "/api/mensagens"))
    LOJAS = ("lojas", "Lojas virtuais", "Pedidos da Shopify, WooCommerce e Nuvemshop entram no funil.",
             ("/api/lojas",))
    PREVISAO = ("previsao", "Previsão de vendas", "Previsão do mês com ajuste do gestor e inspeção do pipeline.",
                ("/api/previsao", "/api/relatorios/inspecao"))
    AUTOMACOES = ("automacoes", "Automações", "Regras que criam tarefas, trocam responsável e mudam etapa sozinhas.",
                  ("/api/automacoes",))
    PROPOSTAS = ("propostas", "Portfólio e propostas", "Produtos, tabelas de preço, proposta em PDF e aprovação de desconto.",
                 ("/api/produtos", "/api/tabelas-preco", "/api/aprovacoes"))
    METAS = ("metas", "Metas e ranking", "Metas por vendedor e ranking da equipe.",
             ("/api/metas",))
    INTEGRACOES = ("integracoes", "API e planilhas", "Chave de API para integrar outros sistemas e importação de planilhas.",
                   ("/api/integracao/", "/api/chaves", "/api/importacao", "/api/conexoes", "/api/webhooks"))
    # O cadastro do cliente (/api/organizacoes, /api/contatos) fica na base: a oportunidade depende dele.
    RELACIONAMENTO = ("relacionamento", "Relacionamento e pós-venda", "Carteira de clientes, contratos, faturamento e pós-venda.",
                      ("/api/contratos", "/api/faturamento"))
    # As tarefas da oportunidade (/api/atividades) ficam na base; o módulo é a tela de agenda com o calendário.
    AGENDA = ("agenda", "Agenda", "Calendário de compromissos, tarefas e ligações da equipe.",
              ("/api/atividades/calendario",))
    RELATORIOS = ("relatorios", "Relatórios", "Relatório de vendas por vendedor e por período.",
                  ("/api/relatorios/vendas",))
    CHAT = ("chat", "Chat da equipe", "Conversas e grupos internos entre as pessoas da empresa.",
            ("/api/chat",))
    BI = ("bi", "BI", "Análises livres dos dados do CRM (tabela dinâmica e gráficos), com Excel, PDF e envio ao chat.",
          ("/api/bi",))

    def __init__(self, chave: str, nome: str, descricao: str, prefixos: tuple[str, ...]):
        self.chave = chave
        self.nome = nome
        self.descricao = descricao
        self.prefixos = prefixos

    @classmethod
    def da_rota(cls, uri: str) -> "Modulo | None":
        """Módulo exigido por uma rota da API (None = base, liberada para todos)."""
        # Itens, proposta e aprovação ficam dentro de /api/oportunidades/{id}/...
        if uri.startswith("/api/oportunidades/") and uri.endswith(("/itens", "/proposta", "/aprovacao")):
            return cls.PROPOSTAS
        if uri == "/api/mensagens/estado":
            return None  # responde "desligado" em vez de bloquear
        for m in cls:
            if uri.startswith(m.prefixos):
                return m
        return None

    @classmethod
    def da_chave(cls, chave: str | None) -> "Modulo | None":
        for m in cls:
            if m.chave == chave:
                return m
        return None
