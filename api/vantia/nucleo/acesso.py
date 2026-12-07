"""Quem está logado nesta requisição e o que ele pode ver.

- Administrador: tudo.
- Gestor: ele e a equipe dele (time). Sem equipe definida, tudo (como antes dos times).
- Vendedor: só o que é dele.
Organizações e contatos são a base comum da empresa e todos veem.
"""
from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, field

from vantia.nucleo.erros import AcessoNegado, NegocioException

ADMIN, GESTOR, VENDEDOR = "ADMIN", "GESTOR", "VENDEDOR"
PAPEIS = (ADMIN, GESTOR, VENDEDOR)


@dataclass(frozen=True)
class UsuarioLogado:
    """Montado a partir do banco a cada requisição, não só do token.

    equipe: para gestor com time, os ids que ele enxerga (ele + a equipe); None = sem restrição de time.
    suporte_vantia: nome de quem da Vantia está usando a conta como suporte ("entrar como"); None = a própria pessoa.
    integracao: a requisição veio com chave de API (age em nome de quem criou a chave).
    """

    id: int
    empresa_id: int
    papel: str
    nome: str
    email: str
    equipe: list[int] | None = None
    suporte_vantia: str | None = None
    plataforma: bool = False
    integracao: bool = False
    chave_api_id: int | None = None

    @property
    def is_admin(self) -> bool:
        return self.papel == ADMIN


@dataclass(frozen=True)
class OperadorLogado:
    """Pessoa da equipe Vantia logada no Console (fora das empresas)."""

    id: int
    nome: str
    email: str


_usuario: ContextVar[UsuarioLogado | None] = ContextVar("vantia_usuario", default=None)
_operador: ContextVar[OperadorLogado | None] = ContextVar("vantia_operador", default=None)
_ip: ContextVar[str | None] = ContextVar("vantia_ip", default=None)


def eu() -> UsuarioLogado:
    u = _usuario.get()
    if u is None:
        raise RuntimeError("Sem usuário logado")
    return u


def eu_ou_none() -> UsuarioLogado | None:
    return _usuario.get()


def operador() -> OperadorLogado:
    o = _operador.get()
    if o is None:
        raise RuntimeError("Sem operador logado")
    return o


def operador_ou_none() -> OperadorLogado | None:
    return _operador.get()


def ip_atual() -> str | None:
    return _ip.get()


@dataclass(frozen=True)
class Escopo:
    """Escopo de responsáveis para as consultas: todos = sem restrição; senão, só estes ids."""

    todos: bool
    ids: list[int] = field(default_factory=lambda: [-1])

    @staticmethod
    def visivel() -> "Escopo":
        """O que o usuário logado pode ver."""
        v = ids_visiveis()
        return Escopo(True) if v is None else Escopo(False, v)

    @staticmethod
    def com_filtro(responsavel_id: int | None) -> "Escopo":
        """O visível, filtrado por um responsável escolhido na tela (None = sem filtro)."""
        if responsavel_id is None or responsavel_id <= 0:
            return Escopo.visivel()
        v = ids_visiveis()
        # Pedir para ver alguém fora do próprio escopo não abre nada: o filtro é ignorado.
        if v is not None and responsavel_id not in v:
            return Escopo.visivel()
        return Escopo(False, [responsavel_id])

    @staticmethod
    def de(usuario_id: int) -> "Escopo":
        """Só uma pessoa (ex.: "minhas próximas atividades")."""
        return Escopo(False, [usuario_id])

    def inclui(self, usuario_id: int | None) -> bool:
        return self.todos or usuario_id in self.ids

    def filtrar(self, coluna):
        """Condição SQLAlchemy para a coluna do responsável (ex.: Oportunidade.responsavel_id)."""
        from sqlalchemy import true

        return true() if self.todos else coluna.in_(self.ids)


def ve_tudo() -> bool:
    """Administrador ou gestor: cria/edita para outras pessoas, exclui, vê relatórios."""
    return eu().papel != VENDEDOR


def ids_visiveis() -> list[int] | None:
    """None = sem restrição; senão, os ids de responsáveis visíveis."""
    u = eu()
    if u.papel == ADMIN:
        return None
    if u.papel == GESTOR:
        return u.equipe
    return [u.id]


def exigir_ver(responsavel_id: int | None, oque: str) -> None:
    """Registro fora do escopo responde como inexistente, igual a registro de outra empresa."""
    if responsavel_id is None:
        if eu().papel == VENDEDOR:
            raise NegocioException.nao_encontrado(oque)
        return
    if not Escopo.visivel().inclui(responsavel_id):
        raise NegocioException.nao_encontrado(oque)


def exigir_gestao() -> None:
    if not ve_tudo():
        raise AcessoNegado()


def exigir_papel(*papeis: str) -> None:
    if eu().papel not in papeis:
        raise AcessoNegado()
