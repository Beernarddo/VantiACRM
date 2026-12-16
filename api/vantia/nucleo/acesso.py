"""Quem está logado nesta requisição e o que ele pode ver.

- Administrador: tudo.
- Gestor: ele e a equipe dele (time). Sem equipe definida, tudo (como antes dos times).
- Vendedor: só o que é dele.
Organizações e contatos são a base comum da empresa e todos veem.
"""
from __future__ import annotations

import ipaddress
import os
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
    """IP de quem fez a requisição, já pela regra de proxy confiável (ver `ip_do_cliente`)."""
    return _ip.get()


# ---------------------------------------------------------------- de que IP veio a requisição
#
# A REGRA FICA SÓ AQUI. O cabeçalho X-Forwarded-For é escrito por quem chama: só vale quando a conexão
# chega de um proxy NOSSO, e dele só vale o que o NOSSO proxy acrescentou (o fim da lista).
#
# - VANTIA_PROXIES_CONFIAVEIS: redes (CIDR, separadas por vírgula) de onde aceitamos o cabeçalho.
#   Padrão: a própria máquina e as redes privadas, que é onde ficam a rede do Docker e o nginx do
#   serviço "web". Conexão vinda de fora dessas redes: o cabeçalho é ignorado e vale o IP da conexão.
# - VANTIA_PROXY_SALTOS: quantos proxies nossos ficam na frente da API (padrão 1 = só o nginx do
#   "web", que acrescenta o IP de quem conectou nele). Com um proxy de HTTPS na frente do nginx, que
#   também acrescente o IP, use 2. Vale o item nessa posição contando do fim; o resto da lista é
#   texto do cliente e nunca é usado.
#
# Para isto valer, o uvicorn NÃO pode reescrever o IP da conexão a partir do cabeçalho
# (suba com --no-proxy-headers; ver api/Dockerfile).

_PROXIES_PADRAO = "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"
_redes_cache: tuple[str, tuple] | None = None


def _redes_confiaveis() -> tuple:
    global _redes_cache
    bruto = os.environ.get("VANTIA_PROXIES_CONFIAVEIS", "").strip() or _PROXIES_PADRAO
    if _redes_cache is None or _redes_cache[0] != bruto:
        redes = []
        for parte in bruto.split(","):
            try:
                redes.append(ipaddress.ip_network(parte.strip(), strict=False))
            except ValueError:
                continue  # item mal escrito não vira "confio em todo mundo"
        _redes_cache = (bruto, tuple(redes))
    return _redes_cache[1]


def _saltos() -> int:
    try:
        return max(1, min(int(os.environ.get("VANTIA_PROXY_SALTOS", "1")), 5))
    except ValueError:
        return 1


def _ip_valido(texto: str | None) -> str | None:
    """O IP em forma canônica, ou None se o texto não for um IP (com ou sem porta/colchetes)."""
    if not texto:
        return None
    t = texto.strip()
    if t.startswith("["):  # [2001:db8::1]:1234
        t = t[1:].split("]")[0]
    elif t.count(":") == 1:  # 1.2.3.4:1234
        t = t.split(":")[0]
    try:
        ip = ipaddress.ip_address(t)
    except ValueError:
        return None
    mapeado = getattr(ip, "ipv4_mapped", None)
    return str(mapeado or ip)


def ip_do_cliente(conexao: str | None, x_forwarded_for: str | None) -> str | None:
    """`conexao` = IP de quem abriu a conexão com a API; `x_forwarded_for` = o cabeçalho cru."""
    ip = _ip_valido(conexao)
    if ip is None:
        # Sem IP de conexão conhecido (teste, soquete local): não há proxy em que confiar.
        return conexao[:60] if conexao else None
    if not x_forwarded_for or not any(ipaddress.ip_address(ip) in r for r in _redes_confiaveis()):
        return ip
    itens = [i.strip() for i in x_forwarded_for.split(",") if i.strip()]
    n = _saltos()
    if len(itens) < n:
        return ip  # o proxy esperado não escreveu o item dele: não dá para confiar no resto
    return _ip_valido(itens[-n]) or ip


def ip_publico(ip: str | None) -> bool:
    """IP da internet (não é rede interna nem a própria máquina)? Os limites por IP só valem para
    estes: atrás de um proxy mal configurado todo mundo aparece com o mesmo IP interno, e um limite
    por IP trancaria todos de uma vez."""
    try:
        return ip is not None and ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


def grupo_do_ip(ip: str | None) -> str | None:
    """Chave para contar por IP: o IPv4 inteiro; no IPv6, a rede /64 (uma casa tem a /64 inteira)."""
    try:
        a = ipaddress.ip_address(ip or "")
    except ValueError:
        return None
    if a.version == 6:
        return str(ipaddress.ip_network(f"{a}/64", strict=False).network_address) + "/64"
    return str(a)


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
