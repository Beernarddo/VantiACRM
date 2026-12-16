"""Verificação em duas etapas (app autenticador). A pessoa liga em Meu perfil: lê o QR code, confirma
com um código e recebe 8 códigos de recuperação (cada um vale uma vez, para quando perder o celular).
O administrador da empresa pode desligar a de alguém que perdeu o acesso.
"""
from __future__ import annotations

import secrets

from vantia.modelos import Usuario
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.comum import qrcode
from vantia.nucleo import seguranca
from vantia.nucleo.acesso import eu
from vantia.nucleo.comum import buscar
from vantia.nucleo.erros import conflito, invalido


_ALFABETO_RECUPERACAO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _eu() -> Usuario:
    return buscar(Usuario, eu().id, "Usuário")


def iniciar() -> dict:
    """Gera um segredo novo (ainda desligado até confirmar com um código)."""
    u = _eu()
    if u.totp_ativo:
        raise conflito("A verificação em duas etapas já está ligada.")
    segredo = seguranca.totp_novo_segredo()
    u.totp_segredo = seguranca.cifrar(segredo)
    uri = seguranca.totp_uri(segredo, u.email, "Vantia CRM")
    return {"segredo": segredo, "qrSvg": qrcode.svg(uri), "uri": uri}


def ativar(codigo: str | None) -> dict:
    u = _eu()
    if u.totp_ativo:
        raise conflito("A verificação em duas etapas já está ligada.")
    if u.totp_segredo is None:
        raise invalido("Comece pelo QR code.")
    passo = seguranca.totp_passo(seguranca.decifrar(u.totp_segredo), codigo)
    if passo is None:
        raise invalido("Código não confere. Confira a hora do celular e digite o código atual.")
    codigos, hashes = [], []
    for _ in range(8):
        # 8 caracteres de um alfabeto sem letras/números parecidos (40 bits), em dois grupos de 4.
        c = "".join(secrets.choice(_ALFABETO_RECUPERACAO) for _ in range(8))
        c = c[:4] + "-" + c[4:]
        codigos.append(c)
        hashes.append(seguranca.sha256_hex(c))
    u.totp_recuperacao = seguranca.cifrar(",".join(hashes))
    u.totp_ativo = True
    u.totp_ultimo_passo = passo  # o código que ligou não serve para entrar em seguida
    u.encerrar_sessoes()
    anotar("2FA_ATIVADA", "As outras sessões foram encerradas")
    return {"codigosRecuperacao": codigos, "token": _token_novo(u)}


def desativar(senha: str | None) -> dict:
    """A própria pessoa desliga, confirmando a senha. Devolve {"token"}: a sessão desta tela continua,
    as outras caem."""
    u = _eu()
    if senha is None or not seguranca.senha_confere(senha, u.senha_hash):
        raise invalido("Senha não confere.")
    _desligar(u)
    anotar("2FA_DESATIVADA", "As outras sessões foram encerradas")
    return {"token": _token_novo(u)}


def desativar_de(usuario_id: int) -> None:
    """Administrador desliga a de outra pessoa (perdeu o celular e os códigos)."""
    u = buscar(Usuario, usuario_id, "Usuário")
    _desligar(u)
    anotar("2FA_DESATIVADA", f"De {u.nome} (pelo administrador)")


def _token_novo(u: Usuario) -> str:
    """Token já na versão de sessão nova, para a tela que fez a mudança não cair junto."""
    return seguranca.jwt_gerar(u.id, u.empresa_id, u.sessao_versao)


def confere(u: Usuario, codigo: str | None) -> bool:
    """Confere código do app ou de recuperação (este é gasto). Usado no login. O código do app vale
    uma vez: o passo aceito fica gravado e o mesmo código (ou um mais antigo) é recusado depois."""
    if not u.totp_ativo or codigo is None:
        return False
    passo = seguranca.totp_passo(seguranca.decifrar(u.totp_segredo), codigo, u.totp_ultimo_passo)
    if passo is not None:
        u.totp_ultimo_passo = passo
        return True
    c = codigo.strip().upper()
    if len(c) == 8:
        c = c[:4] + "-" + c[4:]
    guardados = seguranca.decifrar(u.totp_recuperacao)
    if guardados is None or not guardados.strip():
        return False
    hashes = guardados.split(",")
    h = seguranca.sha256_hex(c)
    if h not in hashes:
        return False
    hashes.remove(h)
    u.totp_recuperacao = seguranca.cifrar(",".join(hashes))
    return True


def _desligar(u: Usuario) -> None:
    """Desligar muda o que protege a conta: as sessões abertas da pessoa caem."""
    u.totp_ativo = False
    u.totp_segredo = None
    u.totp_recuperacao = None
    u.totp_ultimo_passo = None
    u.desafio_2fa = None
    u.encerrar_sessoes()
