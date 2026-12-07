"""Canais de mensagens (WhatsApp e e-mail) e as mensagens enviadas/recebidas."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.contato import Contato
    from vantia.modelos.oportunidade import Oportunidade
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class CanalTipo(EnumTexto):
    WHATSAPP = "WHATSAPP"
    EMAIL = "EMAIL"


class Canal(DaEmpresa, Base):
    """Canal de mensagens da empresa (WhatsApp da Meta ou e-mail). config é JSON cifrado pelo Cofre.

    Construtor Java: Canal(tipo, chave) -> `Canal(tipo=..., chave=...)`.
    Atribuir `config` renova `atualizado_em` (o setConfig do Java).
    """

    __tablename__ = "canais"

    Tipo = CanalTipo

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tipo: Mapped[CanalTipo] = coluna_enum(CanalTipo, 12)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    # Parte secreta da URL do webhook (o WhatsApp chama /api/publico/whatsapp/{chave}).
    chave: Mapped[str] = mapped_column(String(60))
    config: Mapped[str | None] = mapped_column(String(4000))
    atualizado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    @validates("config")
    def _ao_configurar(self, _chave, valor):
        self.atualizado_em = agora()
        return valor


class MensagemDirecao(EnumTexto):
    ENVIADA = "ENVIADA"
    RECEBIDA = "RECEBIDA"


class MensagemStatus(EnumTexto):
    """SIMULADA = canal sem configuração (desenvolvimento): gravada, mas não saiu."""

    ENVIADA = "ENVIADA"
    ENTREGUE = "ENTREGUE"
    LIDA = "LIDA"
    RECEBIDA = "RECEBIDA"
    FALHOU = "FALHOU"
    SIMULADA = "SIMULADA"


class Mensagem(DaEmpresa, Base):
    """Mensagem de WhatsApp ou e-mail, enviada pelo Vantia ou recebida pelo webhook.

    Construtor Java: Mensagem(canal, direcao, numero, texto) -> `Mensagem(canal=..., direcao=..., numero=..., texto=...)`.
    Como no Java, quando não informados: `status` nasce RECEBIDA se a direção é RECEBIDA (senão ENVIADA)
    e `lida` nasce True só nas enviadas.
    """

    __tablename__ = "mensagens"

    Direcao = MensagemDirecao
    Status = MensagemStatus

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    canal: Mapped[CanalTipo] = coluna_enum(CanalTipo, 12)
    direcao: Mapped[MensagemDirecao] = coluna_enum(MensagemDirecao, 10)
    status: Mapped[MensagemStatus] = coluna_enum(MensagemStatus, 12)
    # Telefone (só dígitos) ou e-mail do outro lado.
    numero: Mapped[str] = mapped_column(String(160))
    nome_externo: Mapped[str | None] = mapped_column(String(120))
    contato_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("contatos.id"))
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    oportunidade_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    usuario_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    assunto: Mapped[str | None] = mapped_column(String(200))
    texto: Mapped[str] = mapped_column(String(4000))
    erro: Mapped[str | None] = mapped_column(String(300))
    id_externo: Mapped[str | None] = mapped_column(String(160))
    lida: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    contato: Mapped["Contato | None"] = relationship(foreign_keys=[contato_id])
    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])
    oportunidade: Mapped["Oportunidade | None"] = relationship(foreign_keys=[oportunidade_id])
    usuario: Mapped["Usuario | None"] = relationship(foreign_keys=[usuario_id])

    def __init__(self, **kw):
        direcao = kw.get("direcao")
        if direcao is not None:
            recebida = direcao == MensagemDirecao.RECEBIDA
            kw.setdefault("status", MensagemStatus.RECEBIDA if recebida else MensagemStatus.ENVIADA)
            kw.setdefault("lida", direcao == MensagemDirecao.ENVIADA)
        super().__init__(**kw)
