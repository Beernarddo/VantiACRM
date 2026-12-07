"""Atividades: tarefas, reuniões, ligações, e-mails, WhatsApp e notas."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.contato import Contato
    from vantia.modelos.oportunidade import Oportunidade
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class AtividadeTipo(EnumTexto):
    TAREFA = "TAREFA"
    REUNIAO = "REUNIAO"
    LIGACAO = "LIGACAO"
    EMAIL = "EMAIL"
    WHATSAPP = "WHATSAPP"
    NOTA = "NOTA"


class AtividadeResultadoLigacao(EnumTexto):
    ATENDEU = "ATENDEU"
    NAO_ATENDEU = "NAO_ATENDEU"
    CAIXA_POSTAL = "CAIXA_POSTAL"
    NUMERO_ERRADO = "NUMERO_ERRADO"
    RETORNAR = "RETORNAR"


class Atividade(DaEmpresa, Base):
    """Tarefa, reunião, ligação, e-mail, WhatsApp ou nota. Com prazo e não concluída = pendente.
    Nota e ligação registrada já nascem concluídas (são registro do que aconteceu).

    Construtor Java: Atividade(tipo, titulo, responsavel, criadoPor) ->
    `Atividade(tipo=..., titulo=..., responsavel=..., criado_por=...)`.
    """

    __tablename__ = "atividades"

    Tipo = AtividadeTipo
    ResultadoLigacao = AtividadeResultadoLigacao

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[AtividadeTipo] = coluna_enum(AtividadeTipo, 12)
    titulo: Mapped[str] = mapped_column(String(160))
    descricao: Mapped[str | None] = mapped_column(String(4000))
    prazo: Mapped[dt.datetime | None] = mapped_column(DateTime)
    concluida: Mapped[bool] = mapped_column(Boolean, default=False)
    concluida_em: Mapped[dt.datetime | None] = mapped_column(DateTime)
    resultado_ligacao: Mapped[AtividadeResultadoLigacao | None] = coluna_enum(AtividadeResultadoLigacao, 20)
    duracao_min: Mapped[int | None] = mapped_column(Integer)
    responsavel_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_por_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    oportunidade_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    contato_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("contatos.id"))
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    # Lembrete de tarefa já avisado (para não repetir). Existe na tabela (V21) mas NÃO estava na
    # entidade Java: os avisos no celular a liam/gravavam por SQL.
    avisado_em: Mapped[dt.datetime | None] = mapped_column(DateTime)

    responsavel: Mapped["Usuario"] = relationship(foreign_keys=[responsavel_id])
    criado_por: Mapped["Usuario"] = relationship(foreign_keys=[criado_por_id])
    oportunidade: Mapped["Oportunidade | None"] = relationship(foreign_keys=[oportunidade_id])
    contato: Mapped["Contato | None"] = relationship(foreign_keys=[contato_id])
    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])

    def concluir(self, sim: bool) -> None:
        self.concluida = sim
        self.concluida_em = agora() if sim else None
