"""Anexos: arquivos guardados no banco."""
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa

if TYPE_CHECKING:
    from vantia.modelos.oportunidade import Oportunidade
    from vantia.modelos.organizacao import Organizacao
    from vantia.modelos.usuario import Usuario


class Anexo(DaEmpresa, Base):
    """Arquivo guardado no banco (bytea), ligado a um cliente ou a uma oportunidade.

    Construtor Java: Anexo(organizacao, oportunidade, nome, tipo, conteudo, usuario) -> os mesmos nomes.
    `tamanho` é preenchido sozinho ao atribuir `conteudo`. O conteúdo só é lido do banco quando
    acessado (deferred), para listar anexos sem carregar os arquivos.
    """

    __tablename__ = "anexos"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    organizacao_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("organizacoes.id"))
    oportunidade_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("oportunidades.id"))
    nome: Mapped[str] = mapped_column(String(200))
    tipo: Mapped[str] = mapped_column(String(120))
    tamanho: Mapped[int] = mapped_column(BigInteger, default=0)
    conteudo: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)

    organizacao: Mapped["Organizacao | None"] = relationship(foreign_keys=[organizacao_id])
    oportunidade: Mapped["Oportunidade | None"] = relationship(foreign_keys=[oportunidade_id])
    usuario: Mapped["Usuario"] = relationship(foreign_keys=[usuario_id])

    @validates("conteudo")
    def _medir(self, _chave, valor):
        if valor is not None:
            self.tamanho = len(valor)
        return valor
