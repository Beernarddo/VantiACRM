"""Tabelas do Vantia (SQLAlchemy), um arquivo por assunto, com o nome do pacote Java de origem.

Importe sempre daqui: `from vantia.modelos import Oportunidade, Usuario, Papel`. Importar este pacote
carrega TODOS os modelos, o que o SQLAlchemy precisa para ligar os relacionamentos entre eles.

Convenções (valem para todos):
- Atributo Python = nome da COLUNA. Chave estrangeira: `responsavel_id` (o id) + `responsavel` (o objeto).
  Única exceção: TabelaPreco, cuja coluna se chama "atualizado_por" -> `atualizado_por_id` + `atualizado_por`.
- Enum gravado como texto pelo NOME (VARCHAR, sem tipo nativo). Os enums internos do Java ganharam o
  nome da classe na frente (Lead.Status -> LeadStatus) e continuam acessíveis como `Lead.Status`.
- Não há __init__ próprio: `Lead(razao_social=..., responsavel=...)`. Os valores padrão das colunas
  (criado_em, ativo, status...) já valem assim que o objeto é criado (ver _base.py).
- Só as 30 entidades do Java. Tabela sem entidade (chat, push, auditoria, planos...) usa SQL com text().
"""
from vantia.modelos._base import EnumTexto
from vantia.modelos.anexo import Anexo
from vantia.modelos.atividade import Atividade, AtividadeResultadoLigacao, AtividadeTipo
from vantia.modelos.automacao import Automacao, AutomacaoAcao, AutomacaoExecucao, AutomacaoTipo
from vantia.modelos.campo import CampoPersonalizado, CampoPersonalizadoEntidade, CampoPersonalizadoTipo
from vantia.modelos.canal import Canal, CanalTipo, Mensagem, MensagemDirecao, MensagemStatus
from vantia.modelos.contato import Contato
from vantia.modelos.contrato import Contrato, ContratoStatus
from vantia.modelos.distribuicao import RegraDistribuicao, RegraDistribuicaoCampo
from vantia.modelos.empresa import CampoPersonalizacao, Empresa, Personalizacao, Segmento, SegmentoEtapa
from vantia.modelos.faturamento import Faturamento
from vantia.modelos.funil import Etapa
from vantia.modelos.integracao import ChaveApi
from vantia.modelos.lead import Lead, LeadStatus, RegraPontuacao, RegraPontuacaoOperador
from vantia.modelos.loja import Loja, LojaEvento, LojaEventoResultado, LojaPlataforma
from vantia.modelos.mensagem import ModeloMensagem, ModeloMensagemCanal
from vantia.modelos.meta import Meta
from vantia.modelos.oportunidade import (
    EventoOportunidade,
    EventoOportunidadeTipo,
    HistoricoOportunidade,
    Oportunidade,
    OportunidadeAprovacao,
    OportunidadeCategoria,
    OportunidadeStatus,
)
from vantia.modelos.organizacao import Organizacao, OrganizacaoSituacao
from vantia.modelos.perda import MotivoPerda
from vantia.modelos.previsao import AjustePrevisao
from vantia.modelos.produto import ItemOportunidade, Produto, TabelaPreco
from vantia.modelos.relacionamento import OrganizacaoAlteracao, Relacionamento
from vantia.modelos.usuario import Papel, Usuario
from vantia.nucleo.db import Base, DaEmpresa

# As 30 entidades (uma por tabela).
MODELOS = (
    Anexo, Atividade, Automacao, AutomacaoExecucao, CampoPersonalizado, Canal, Mensagem, Contato,
    RegraDistribuicao, Empresa, Etapa, ChaveApi, Lead, RegraPontuacao, Loja, LojaEvento, ModeloMensagem,
    Meta, EventoOportunidade, HistoricoOportunidade, Oportunidade, Organizacao, MotivoPerda,
    AjustePrevisao, ItemOportunidade, Produto, TabelaPreco, OrganizacaoAlteracao, Relacionamento, Usuario,
    Contrato,  # nasceu no Vantia (não veio do Java): o que o cliente tem contratado
    Faturamento,  # também do Vantia: quanto o cliente pagou em cada mês
)

__all__ = [
    "Base", "DaEmpresa", "EnumTexto", "MODELOS",
    "Anexo",
    "Atividade", "AtividadeResultadoLigacao", "AtividadeTipo",
    "Automacao", "AutomacaoAcao", "AutomacaoExecucao", "AutomacaoTipo",
    "CampoPersonalizado", "CampoPersonalizadoEntidade", "CampoPersonalizadoTipo",
    "Canal", "CanalTipo", "Mensagem", "MensagemDirecao", "MensagemStatus",
    "Contato",
    "Contrato", "ContratoStatus",
    "Faturamento",
    "RegraDistribuicao", "RegraDistribuicaoCampo",
    "CampoPersonalizacao", "Empresa", "Personalizacao", "Segmento", "SegmentoEtapa",
    "Etapa",
    "ChaveApi",
    "Lead", "LeadStatus", "RegraPontuacao", "RegraPontuacaoOperador",
    "Loja", "LojaEvento", "LojaEventoResultado", "LojaPlataforma",
    "ModeloMensagem", "ModeloMensagemCanal",
    "Meta",
    "EventoOportunidade", "EventoOportunidadeTipo", "HistoricoOportunidade", "Oportunidade",
    "OportunidadeAprovacao", "OportunidadeCategoria", "OportunidadeStatus",
    "Organizacao", "OrganizacaoSituacao",
    "MotivoPerda",
    "AjustePrevisao",
    "ItemOportunidade", "Produto", "TabelaPreco",
    "OrganizacaoAlteracao", "Relacionamento",
    "Usuario", "Papel",
]
