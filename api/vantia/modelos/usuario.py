"""Usuários das empresas clientes e seus papéis."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from vantia.modelos._base import EnumTexto, coluna_enum
from vantia.nucleo.comum import agora
from vantia.nucleo.db import Base, DaEmpresa


class Papel(EnumTexto):
    """ADMIN: dono da conta (usuários, dados da empresa e tudo de vendas).
    GESTOR: vê e gerencia o trabalho da equipe toda, sem mexer em usuários.
    VENDEDOR: trabalha a própria carteira.
    """

    ADMIN = "ADMIN"
    GESTOR = "GESTOR"
    VENDEDOR = "VENDEDOR"


class Usuario(DaEmpresa, Base):
    """Pessoa que entra no sistema.

    Construtor Java: Usuario(nome, email, senhaHash, papel) -> aqui
    `Usuario(nome=..., email=..., senha_hash=..., papel=...)`. O e-mail é normalizado ao ser atribuído.
    """

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    # E-mail único no sistema todo: é ele que diz, no login, de qual empresa a pessoa é.
    email: Mapped[str] = mapped_column(String(160))
    senha_hash: Mapped[str] = mapped_column(String(100))
    papel: Mapped[Papel] = coluna_enum(Papel, 20)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    # Senha provisória (criada pelo admin): só libera o sistema depois de trocar.
    trocar_senha: Mapped[bool] = mapped_column(Boolean, default=False)
    criado_em: Mapped[dt.datetime] = mapped_column(DateTime, default=agora)
    ultimo_acesso: Mapped[dt.datetime | None] = mapped_column(DateTime)
    # Gestor da equipe desta pessoa (time). Nulo = sem time.
    gestor_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    # Equipe da Vantia (área Vantia Tech). Definido na subida pela lista vantia.plataforma.admins.
    plataforma: Mapped[bool] = mapped_column(Boolean, default=False)
    # Verificação em duas etapas: segredo TOTP e códigos de recuperação, cifrados pelo Cofre.
    totp_segredo: Mapped[str | None] = mapped_column(String(300))
    totp_ativo: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_recuperacao: Mapped[str | None] = mapped_column(String(1000))
    # Último passo (janela de 30 s) do app já aceito: o mesmo código não vale duas vezes.
    totp_ultimo_passo: Mapped[int | None] = mapped_column(BigInteger)
    # Desafio do segundo passo do login em aberto (SHA-256 do identificador): vale uma vez, e só o último.
    desafio_2fa: Mapped[str | None] = mapped_column(String(64))
    # Versão de sessão: vai no token; somar 1 derruba as sessões abertas (ver nucleo/seguranca.py).
    sessao_versao: Mapped[int] = mapped_column(Integer, default=0)

    def encerrar_sessoes(self) -> None:
        """Os tokens já emitidos deixam de valer (senha trocada, 2FA mudou, acesso desativado)."""
        self.sessao_versao = (self.sessao_versao or 0) + 1

    @staticmethod
    def normalizar_email(email: str | None) -> str | None:
        return None if email is None else email.strip().lower()

    @validates("email")
    def _normalizar_email(self, _chave, valor):
        # No Java o e-mail só entrava pelo construtor, que normalizava.
        return Usuario.normalizar_email(valor)
