"""Catálogo do BI: de onde vêm os dados e quais campos a pessoa pode cruzar.

REGRA DE SEGURANÇA: a tela só manda CHAVES ("oportunidades", "etapa", "valor"). Toda expressão SQL
sai deste arquivo; nada do que vem da tela vira SQL. Campo ou fonte fora do catálogo = erro 400.

Cada fonte diz também qual coluna é o "dono" do registro (`escopo`): o vendedor só agrega o que é
dele, o gestor o da equipe, o administrador tudo, como no resto do sistema.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import String, case, cast, func

from vantia.modelos import Atividade, Contrato, Etapa, Faturamento, Lead, Oportunidade, Organizacao, Usuario

TEXTO, DATA, NUMERO = "texto", "data", "numero"
GRAOS = {"dia": "YYYY-MM-DD", "mes": "YYYY-MM", "trimestre": 'YYYY-"T"Q', "ano": "YYYY"}
AGREGACOES = ("soma", "media", "min", "max", "contagem")


@dataclass(frozen=True)
class Campo:
    chave: str
    nome: str
    expr: object
    tipo: str = TEXTO
    formato: str | None = None  # numero: "moeda" ou "numero"
    rotulos: dict[str, str] = field(default_factory=dict)  # texto: valor gravado -> como aparece


@dataclass(frozen=True)
class Fonte:
    chave: str
    nome: str
    de: object  # o FROM, já com as junções
    escopo: object  # coluna do responsável
    campos: tuple[Campo, ...]
    modulo: str | None = None  # módulo do plano exigido (None = base)

    def campo(self, chave: str) -> Campo | None:
        return next((c for c in self.campos if c.chave == chave), None)


def _txt(coluna):
    """Texto limpo: vazio e só espaços contam como "sem valor"."""
    return func.nullif(func.trim(cast(coluna, String)), "")


_resp = Usuario.__table__.alias("bi_resp")
_org = Organizacao.__table__.alias("bi_org")
_sim_nao = lambda cond: case((cond, "Sim"), else_="Não")  # noqa: E731

_STATUS_OP = {"ABERTA": "Aberta", "GANHA": "Ganha", "PERDIDA": "Perdida"}
_STATUS_LEAD = {"NOVO": "Novo", "EM_CONTATO": "Em contato", "QUALIFICADO": "Qualificado", "CONVERTIDO": "Convertido",
                "DESCARTADO": "Descartado"}
_TIPO_ATIV = {"TAREFA": "Tarefa", "REUNIAO": "Reunião", "LIGACAO": "Ligação", "EMAIL": "E-mail", "WHATSAPP": "WhatsApp", "NOTA": "Nota"}
_RESULTADO = {"ATENDEU": "Atendeu", "NAO_ATENDEU": "Não atendeu", "CAIXA_POSTAL": "Caixa postal", "NUMERO_ERRADO": "Número errado",
              "RETORNAR": "Retornar"}
_SITUACAO = {"PROSPECT": "Prospect", "CLIENTE": "Cliente ativo", "INATIVO": "Inativo"}
_STATUS_CONTRATO = {"ATIVO": "Ativo", "ENCERRADO": "Encerrado", "CANCELADO": "Cancelado"}


def _do_cliente(o) -> tuple[Campo, ...]:
    return (Campo("cliente", "Cliente", _txt(o.c.nome)), Campo("segmento", "Segmento", _txt(o.c.segmento)),
            Campo("cidade", "Cidade", _txt(o.c.cidade)), Campo("uf", "UF", _txt(o.c.uf)))


FONTES: tuple[Fonte, ...] = (
    Fonte("oportunidades", "Oportunidades",
          Oportunidade.__table__.outerjoin(Etapa.__table__, Etapa.id == Oportunidade.etapa_id)
          .outerjoin(_resp, _resp.c.id == Oportunidade.responsavel_id).outerjoin(_org, _org.c.id == Oportunidade.organizacao_id),
          Oportunidade.responsavel_id,
          (Campo("status", "Situação", _txt(Oportunidade.status), rotulos=_STATUS_OP),
           Campo("etapa", "Etapa do funil", _txt(Etapa.nome)),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           *_do_cliente(_org),
           Campo("origem", "Origem", _txt(Oportunidade.origem)),
           Campo("produto", "Produto", _txt(Oportunidade.produto)),
           Campo("tipo", "Tipo", _txt(Oportunidade.tipo)),
           Campo("motivo_perda", "Motivo da perda", _txt(Oportunidade.motivo_perda)),
           Campo("criado_em", "Criada em", Oportunidade.criado_em, DATA),
           Campo("fechada_em", "Fechada em", Oportunidade.fechada_em, DATA),
           Campo("previsao_fechamento", "Previsão de fechamento", Oportunidade.previsao_fechamento, DATA),
           Campo("valor", "Valor total", Oportunidade.valor, NUMERO, "moeda"),
           Campo("mensalidade", "Mensalidade", Oportunidade.mensalidade, NUMERO, "moeda"),
           Campo("instalacao", "Instalação", Oportunidade.instalacao, NUMERO, "moeda"),
           Campo("prazo_meses", "Prazo (meses)", Oportunidade.prazo_meses, NUMERO, "numero"),
           Campo("dias_para_fechar", "Dias até fechar",
                 func.extract("epoch", Oportunidade.fechada_em - Oportunidade.criado_em) / 86400.0, NUMERO, "numero"))),
    Fonte("leads", "Leads", Lead.__table__.outerjoin(_resp, _resp.c.id == Lead.responsavel_id), Lead.responsavel_id,
          (Campo("status", "Situação", _txt(Lead.status), rotulos=_STATUS_LEAD),
           Campo("origem", "Origem", _txt(Lead.origem)),
           Campo("campanha", "Campanha", _txt(Lead.campanha)),
           Campo("interesse", "Interesse", _txt(Lead.interesse)),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           Campo("virou_oportunidade", "Virou oportunidade", _sim_nao(Lead.oportunidade_id.is_not(None))),
           Campo("criado_em", "Criado em", Lead.criado_em, DATA)), modulo="leads"),
    Fonte("atividades", "Atividades", Atividade.__table__.outerjoin(_resp, _resp.c.id == Atividade.responsavel_id),
          Atividade.responsavel_id,
          (Campo("tipo", "Tipo", _txt(Atividade.tipo), rotulos=_TIPO_ATIV),
           Campo("concluida", "Concluída", _sim_nao(Atividade.concluida.is_(True))),
           Campo("resultado_ligacao", "Resultado da ligação", _txt(Atividade.resultado_ligacao), rotulos=_RESULTADO),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           Campo("criado_em", "Criada em", Atividade.criado_em, DATA),
           Campo("prazo", "Prazo", Atividade.prazo, DATA),
           Campo("concluida_em", "Concluída em", Atividade.concluida_em, DATA),
           Campo("duracao_min", "Duração (min)", Atividade.duracao_min, NUMERO, "numero"))),
    Fonte("clientes", "Clientes", Organizacao.__table__.outerjoin(_resp, _resp.c.id == Organizacao.responsavel_id),
          Organizacao.responsavel_id,
          (Campo("situacao", "Situação", _txt(Organizacao.situacao), rotulos=_SITUACAO),
           Campo("segmento", "Segmento", _txt(Organizacao.segmento)),
           Campo("cidade", "Cidade", _txt(Organizacao.cidade)),
           Campo("uf", "UF", _txt(Organizacao.uf)),
           Campo("farol", "Farol", _txt(Organizacao.farol)),
           Campo("status_pos_venda", "Status do pós-venda", _txt(Organizacao.status_pos_venda)),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           Campo("cliente_desde", "Cliente desde", Organizacao.cliente_desde, DATA),
           Campo("ultimo_contato", "Último contato", Organizacao.ultimo_contato, DATA),
           Campo("criado_em", "Cadastrado em", Organizacao.criado_em, DATA),
           Campo("potencial", "Potencial", Organizacao.potencial, NUMERO, "moeda"))),
    Fonte("contratos", "Contratos",
          Contrato.__table__.join(_org, _org.c.id == Contrato.organizacao_id).outerjoin(_resp, _resp.c.id == _org.c.responsavel_id),
          _org.c.responsavel_id,
          (Campo("status", "Situação", _txt(Contrato.status), rotulos=_STATUS_CONTRATO),
           Campo("produto", "Produto", _txt(Contrato.produto)),
           *_do_cliente(_org),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           Campo("data_inicio", "Início", Contrato.data_inicio, DATA),
           Campo("data_fim", "Fim", Contrato.data_fim, DATA),
           Campo("valor_mensal", "Valor mensal", Contrato.valor_mensal, NUMERO, "moeda"),
           Campo("valor_instalacao", "Instalação", Contrato.valor_instalacao, NUMERO, "moeda"),
           Campo("quantidade", "Quantidade", Contrato.quantidade, NUMERO, "numero"),
           Campo("prazo_meses", "Prazo (meses)", Contrato.prazo_meses, NUMERO, "numero")), modulo="relacionamento"),
    Fonte("faturamento", "Faturamento",
          Faturamento.__table__.join(_org, _org.c.id == Faturamento.organizacao_id).outerjoin(_resp, _resp.c.id == _org.c.responsavel_id),
          _org.c.responsavel_id,
          (*_do_cliente(_org),
           Campo("responsavel", "Responsável", _txt(_resp.c.nome)),
           Campo("origem", "Origem do lançamento", _txt(Faturamento.origem)),
           Campo("mes", "Mês", Faturamento.mes, DATA),
           Campo("valor", "Valor faturado", Faturamento.valor, NUMERO, "moeda")), modulo="relacionamento"),
)


def fonte(chave: str | None) -> Fonte | None:
    return next((f for f in FONTES if f.chave == chave), None)
