"""Campos personalizados: cada empresa cria os próprios campos."""
from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.db import Base, DaEmpresa


class CampoPersonalizadoEntidade(EnumTexto):
    CLIENTE = "CLIENTE"
    CONTATO = "CONTATO"
    LEAD = "LEAD"
    OPORTUNIDADE = "OPORTUNIDADE"


class CampoPersonalizadoTipo(EnumTexto):
    TEXTO = "TEXTO"
    NUMERO = "NUMERO"
    DATA = "DATA"
    LISTA = "LISTA"
    SIM_NAO = "SIM_NAO"


class CampoPersonalizado(DaEmpresa, Base):
    """Campo criado pela empresa (ex.: "Velocidade", "Nº de linhas") para clientes, contatos, leads e
    oportunidades. Os valores ficam na coluna "extras" de cada registro (JSON por id do campo).

    Construtor Java: CampoPersonalizado(entidade, nome, tipo) -> os mesmos nomes.
    """

    __tablename__ = "campos_personalizados"

    Entidade = CampoPersonalizadoEntidade
    Tipo = CampoPersonalizadoTipo

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    entidade: Mapped[CampoPersonalizadoEntidade] = coluna_enum(CampoPersonalizadoEntidade, 20)
    nome: Mapped[str] = mapped_column(String(60))
    tipo: Mapped[CampoPersonalizadoTipo] = coluna_enum(CampoPersonalizadoTipo, 12)
    # Para LISTA: uma opção por linha.
    opcoes: Mapped[str | None] = mapped_column(String(2000))
    obrigatorio: Mapped[bool] = mapped_column(Boolean, default=False)
    ordem: Mapped[int] = mapped_column(Integer, default=0)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
