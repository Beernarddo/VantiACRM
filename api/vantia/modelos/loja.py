"""Lojas virtuais ligadas ao Vantia e os avisos (webhooks) recebidos delas."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from vantia.modelos._base import EnumTexto, coluna_enum, cortar
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.funil import Etapa
    from vantia.modelos.usuario import Usuario


class LojaPlataforma(EnumTexto):
    SHOPIFY = "SHOPIFY"
    WOOCOMMERCE = "WOOCOMMERCE"
    NUVEMSHOP = "NUVEMSHOP"


class Loja(DaEmpresa, Base):
    """Loja virtual ligada ao Vantia. Os pedidos chegam pelo webhook /api/publico/lojas/{chave}.

    Construtor Java: Loja(plataforma, chave, criadoPor) -> `Loja(plataforma=..., chave=..., criado_por=...)`.
    """

    __tablename__ = "lojas"

    Plataforma = LojaPlataforma

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plataforma: Mapped[LojaPlataforma] = coluna_enum(LojaPlataforma, 20)
    nome: Mapped[str] = mapped_column(String(80))
    # chave = parte secreta da URL do webhook. config = JSON cifrado (segredo do webhook, token, id da loja).
    chave: Mapped[str] = mapped_column(String(60))
    config: Mapped[str | None] = mapped_column(String(4000))
    etapa_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("funil_etapas.id"))
    responsavel_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_por_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    ganhar_quando_pago: Mapped[bool] = mapped_column(Boolean, default=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    pedidos: Mapped[int] = mapped_column(Integer, default=0)
    ultimo_pedido_em: Mapped[dt.datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    etapa: Mapped["Etapa | None"] = relationship(foreign_keys=[etapa_id])
    responsavel: Mapped["Usuario | None"] = relationship(foreign_keys=[responsavel_id])
    criado_por: Mapped["Usuario"] = relationship(foreign_keys=[criado_por_id])

    def contar_pedido(self) -> None:
        self.pedidos = (self.pedidos or 0) + 1
        self.ultimo_pedido_em = agora()


class LojaEventoResultado(EnumTexto):
    CRIADA = "CRIADA"
    ATUALIZADA = "ATUALIZADA"
    GANHA = "GANHA"
    PERDIDA = "PERDIDA"
    IGNORADO = "IGNORADO"
    ERRO = "ERRO"


class LojaEvento(DaEmpresa, Base):
    """Aviso recebido de uma loja e o que o Vantia fez com ele.

    Construtor Java: LojaEvento(lojaId, pedido, evento, resultado, detalhe, oportunidadeId) -> os mesmos
    nomes em snake_case. `pedido` e `evento` são cortados em 60 e `detalhe` em 300.
    Só ids, sem relacionamentos (como no Java).
    """

    __tablename__ = "loja_eventos"

    Resultado = LojaEventoResultado

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    loja_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("lojas.id"))
    recebido_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    pedido: Mapped[str | None] = mapped_column(String(60))
    evento: Mapped[str | None] = mapped_column(String(60))
    resultado: Mapped[LojaEventoResultado] = coluna_enum(LojaEventoResultado, 20)
    detalhe: Mapped[str | None] = mapped_column(String(300))
    oportunidade_id: Mapped[int | None] = mapped_column(BigInteger)

    @validates("pedido", "evento")
    def _cortar_60(self, _chave, valor):
        return cortar(valor, 60)

    @validates("detalhe")
    def _cortar_300(self, _chave, valor):
        return cortar(valor, 300)
