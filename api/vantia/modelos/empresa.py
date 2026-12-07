"""Empresa cliente da Vantia, o modelo de partida (Segmento) e a personalização da conta."""
from __future__ import annotations

import datetime as dt
import enum
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, Boolean, Date, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base


class Empresa(Base):
    """Cliente da Vantia. Não é filtrada por empresa: o acesso passa sempre pelo id do usuário logado.

    Construtor Java: Empresa(nome) -> `Empresa(nome=...)`.
    """

    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    documento: Mapped[str | None] = mapped_column(String(20))
    marca: Mapped[str | None] = mapped_column(String(40))  # nome no topo do sistema; vazio = "Vantia CRM"
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    # Desconto máximo (%) na proposta sem aprovação, por papel. Vazio = sem limite. Admin não tem limite.
    desconto_max_vendedor: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    desconto_max_gestor: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # Modelo de partida (Segmento) e a personalização em JSON (ver Personalizacao).
    segmento: Mapped[str | None] = mapped_column(String(20))
    personalizacao: Mapped[str | None] = mapped_column(String(4000))
    # Plano contratado, módulos extras avulsos e limite próprio de usuários (vazio = do plano). Só a Vantia altera.
    # (plano_id aponta para "planos", tabela sem modelo: é lida por SQL.)
    plano_id: Mapped[int | None] = mapped_column(BigInteger)
    modulos_extras: Mapped[str | None] = mapped_column(String(500))
    max_usuarios: Mapped[int | None] = mapped_column(Integer)
    observacao_vantia: Mapped[str | None] = mapped_column(String(1000))
    # Motivo mostrado no login quando a Vantia suspende a conta (ativa = false).
    bloqueio_motivo: Mapped[str | None] = mapped_column(String(200))
    # As quatro abaixo existem na tabela (V24) mas NÃO estavam na entidade Java: o cadastro e o console
    # as liam/gravavam por SQL. Ficam aqui para quem quiser usar o modelo.
    # teste_ate: conta em teste grátis até essa data (vazio = cliente pagante).
    teste_ate: Mapped[dt.date | None] = mapped_column(Date)
    teste_avisado_em: Mapped[dt.datetime | None] = mapped_column(DateTime)
    # valor_combinado: mensalidade negociada (vazio = preço de tabela: plano + extras).
    valor_combinado: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    # pago_desde: quando virou cliente pagante.
    pago_desde: Mapped[dt.date | None] = mapped_column(Date)


# ---------------------------------------------------------------- personalização


@dataclass(frozen=True)
class CampoPersonalizacao:
    """Um campo fixo da oportunidade na personalização: aparece? com que rótulo? (record Personalizacao.Campo)"""

    visivel: bool
    rotulo: str | None


@dataclass(frozen=True)
class Personalizacao:
    """Como o CRM aparece para uma empresa cliente: módulos do menu que ela não usa, nome e
    visibilidade dos campos da oportunidade e as opções do campo "Tipo". É só apresentação:
    os dados continuam aceitos pela API (uma integração pode mandar mensalidade mesmo escondida).

    Guardada em Empresa.personalizacao como JSON (`para_dict`/`de_dict`, chaves camelCase como no Java).
    """

    modulos_desligados: Any = field(default_factory=tuple)   # nomes dos módulos (depois de normalizada: tupla em ordem alfabética)
    campos: Any = field(default_factory=dict)                 # chave do campo -> CampoPersonalizacao
    tipos: Any = field(default_factory=tuple)                 # opções do campo "Tipo"

    Campo = CampoPersonalizacao

    # Módulos que podem ser desligados (as chaves são as rotas do menu; "leads" = prospecção).
    MODULOS = {
        "relacionamento": "Relacionamento (carteira e contatos)",
        "conversas": "Conversas (WhatsApp e e-mail)",
        "agenda": "Agenda",
        "portfolio": "Portfólio de produtos",
        "leads": "Leads (prospecção)",
    }
    # Campos fixos da oportunidade que podem ser renomeados/escondidos, com o rótulo original.
    CAMPOS = {
        "produto": "Produto",
        "tipo": "Tipo",
        "mensalidade": "Mensalidade",
        "instalacao": "Instalação",
        "valor": "Valor total",
    }
    TIPOS_PADRAO = ("Nova venda", "Upgrade", "Renovação", "Downgrade", "Migração", "Outro")

    @staticmethod
    def padrao() -> "Personalizacao":
        return Personalizacao((), {}, ()).normalizada()

    @staticmethod
    def de(desligados, escondidos, rotulos, tipos) -> "Personalizacao":
        """Atalho para os modelos: campos escondidos e rótulos trocados (o resto fica no padrão)."""
        c = {k: CampoPersonalizacao(k not in escondidos, rotulos.get(k, v)) for k, v in Personalizacao.CAMPOS.items()}
        return Personalizacao(tuple(desligados), c, tuple(tipos)).normalizada()

    def normalizada(self) -> "Personalizacao":
        """Completa o que faltar com o padrão e corta o que não vale. Nunca lança erro por chave desconhecida."""
        mods = tuple(sorted({m for m in (self.modulos_desligados or ()) if m in Personalizacao.MODULOS}))
        cs: dict[str, CampoPersonalizacao] = {}
        for k, original in Personalizacao.CAMPOS.items():
            c = None if not self.campos else self.campos.get(k)
            rot = original if c is None or c.rotulo is None or not c.rotulo.strip() else c.rotulo.strip()
            if len(rot) > 40:
                rot = rot[:40]
            # O valor sempre aparece: é ele que soma no funil, na previsão e nas metas.
            vis = k == "valor" or c is None or bool(c.visivel)
            cs[k] = CampoPersonalizacao(vis, rot)
        ts: list[str] = []
        vistos: set[str] = set()
        for t in self.tipos or ():
            if t is None or not t.strip():
                continue
            x = t.strip()[:30]
            if x.lower() not in vistos and len(ts) < 20:
                vistos.add(x.lower())
                ts.append(x)
        if not ts:
            ts.extend(Personalizacao.TIPOS_PADRAO)
        return Personalizacao(mods, cs, tuple(ts))

    def para_dict(self) -> dict:
        """Formato do JSON gravado e devolvido pela API (o mesmo do record Java)."""
        return {
            "modulosDesligados": list(self.modulos_desligados or ()),
            "campos": {k: {"visivel": c.visivel, "rotulo": c.rotulo} for k, c in (self.campos or {}).items()},
            "tipos": list(self.tipos or ()),
        }

    @staticmethod
    def de_dict(d: dict | None) -> "Personalizacao":
        """Lê o JSON (já convertido em dict) SEM normalizar; chame `.normalizada()` em seguida."""
        d = d or {}
        campos = {}
        for k, c in (d.get("campos") or {}).items():
            if isinstance(c, dict):
                campos[k] = CampoPersonalizacao(bool(c.get("visivel", False)), c.get("rotulo"))
        return Personalizacao(tuple(d.get("modulosDesligados") or ()), campos, tuple(d.get("tipos") or ()))


# ---------------------------------------------------------------- segmento


@dataclass(frozen=True)
class SegmentoEtapa:
    """Etapa do funil criada pelo modelo de partida (record Segmento.Etapa)."""

    nome: str
    probabilidade: int


def _etapas(*pares) -> tuple[SegmentoEtapa, ...]:
    return tuple(SegmentoEtapa(pares[i], pares[i + 1]) for i in range(0, len(pares), 2))


class Segmento(str, enum.Enum):
    """Modelos de partida por tipo de negócio. Escolhido na criação da conta (ou depois, em
    Configurações › Personalização): monta o menu, os campos, as etapas do funil e os motivos de perda.
    Tudo continua editável depois.

    Empresa.segmento guarda o NOME (texto). Atributos de cada segmento: `nome`, `descricao`,
    `personalizacao` (Personalizacao), `etapas` (tupla de SegmentoEtapa) e `motivos_perda` (tupla de nomes).
    """

    def __new__(cls, codigo, nome, descricao, personalizacao, etapas, motivos):
        obj = str.__new__(cls, codigo)
        obj._value_ = codigo
        obj.nome = nome
        obj.descricao = descricao
        obj.personalizacao = personalizacao
        obj.etapas = etapas
        obj.motivos_perda = tuple(motivos)
        return obj

    ASSINATURA = (
        "ASSINATURA", "Assinatura / recorrente", "Telecom, internet, software, academias: mensalidade + instalação.",
        Personalizacao.padrao(),
        _etapas("Prospecção", 10, "Qualificação", 25, "Proposta", 50, "Negociação", 75),
        ("Preço", "Escolheu concorrente", "Sem orçamento", "Sem resposta", "Não era o momento", "Produto não atende"))
    ECOMMERCE = (
        "ECOMMERCE", "E-commerce / varejo", "Loja virtual ou física: orçamentos e pedidos, sem carteira de relacionamento.",
        Personalizacao.de({"relacionamento"}, ["mensalidade", "instalacao"],
                          {"tipo": "Canal", "valor": "Valor do pedido"},
                          ["Loja virtual", "WhatsApp", "Instagram", "Marketplace", "Loja física", "Telefone"]),
        _etapas("Novo contato", 10, "Orçamento enviado", 40, "Negociação", 60, "Aguardando pagamento", 85),
        ("Preço", "Frete caro", "Prazo de entrega", "Comprou em outra loja", "Sem estoque", "Desistiu da compra", "Sem resposta"))
    SERVICOS = (
        "SERVICOS", "Serviços B2B", "Consultorias, agências, prestadores: projeto com implantação e parte recorrente.",
        Personalizacao.de(set(), [],
                          {"mensalidade": "Recorrente mensal", "instalacao": "Implantação"},
                          ["Novo cliente", "Expansão", "Renovação", "Projeto pontual"]),
        _etapas("Diagnóstico", 15, "Proposta", 40, "Negociação", 65, "Contrato", 85),
        ("Preço", "Escolheu concorrente", "Sem orçamento", "Projeto adiado", "Escopo não atendido", "Sem resposta"))
    GENERICO = (
        "GENERICO", "Outro tipo de negócio", "Funil simples: só o valor da venda. Você ajusta o resto depois.",
        Personalizacao.de(set(), ["mensalidade", "instalacao", "tipo"], {"valor": "Valor"}, []),
        _etapas("Contato", 10, "Proposta", 40, "Negociação", 70),
        ("Preço", "Escolheu concorrente", "Sem interesse", "Sem resposta", "Outro"))

    def __str__(self) -> str:
        return self.name

    @classmethod
    def de(cls, codigo: str | None) -> "Segmento | None":
        """Código do cadastro: vazio = ASSINATURA (o desenho original do Vantia); desconhecido = None."""
        if codigo is None or not codigo.strip():
            return cls.ASSINATURA
        return cls.__members__.get(codigo.strip().upper())

    def info(self) -> dict:
        """O que as telas listam (record Segmento.Info): código, nome, descrição e nomes das etapas."""
        return {"codigo": self.name, "nome": self.nome, "descricao": self.descricao,
                "etapas": [e.nome for e in self.etapas]}
