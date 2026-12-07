"""Senhas, tokens de sessão (JWT), cofre de segredos, códigos de 2 etapas e limite de tentativas."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import struct
import threading
import time
from collections import deque
from urllib.parse import quote

import bcrypt
import jwt as pyjwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from vantia.config import config
from vantia.nucleo.erros import NegocioException

# ---------------------------------------------------------------- senhas

SENHA_MINIMO = 8
# Sem 0/O, 1/l/I: a senha provisória é lida e digitada por gente.
_ALFABETO = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def validar_senha(senha: str | None) -> None:
    if senha is None or len(senha) < SENHA_MINIMO:
        raise NegocioException(400, f"A senha precisa ter pelo menos {SENHA_MINIMO} caracteres.")
    if len(senha) > 72:
        # Limite do BCrypt: o que passa de 72 bytes é ignorado.
        raise NegocioException(400, "A senha pode ter no máximo 72 caracteres.")
    if senha.isdigit() or senha.isalpha():
        raise NegocioException(400, "Use letras e números na senha.")


def senha_provisoria() -> str:
    c = [secrets.choice(_ALFABETO) for _ in range(10)]
    # Garante ao menos um dígito, para a provisória passar na própria regra.
    c[secrets.randbelow(10)] = secrets.choice("23456789")
    return "".join(c)


def hash_senha(senha: str) -> str:
    # Compatível com o BCrypt do sistema anterior ($2a$/$2b$): contas migradas continuam entrando.
    return bcrypt.hashpw(senha.encode()[:72], bcrypt.gensalt(rounds=10)).decode()


def senha_confere(senha: str | None, guardado: str | None) -> bool:
    if not senha or not guardado:
        return False
    try:
        return bcrypt.checkpw(senha.encode()[:72], guardado.encode())
    except ValueError:
        return False


# Hash de mentira: o login com e-mail inexistente demora o mesmo que com senha errada.
HASH_FALSO = hash_senha("senha-que-ninguem-usa")

# ---------------------------------------------------------------- tokens de sessão (JWT HS256)


def _jwt(claims: dict, segundos: int) -> str:
    agora = int(time.time())
    return pyjwt.encode({**claims, "iat": agora, "exp": agora + segundos}, config().jwt_secret, algorithm="HS256")


def jwt_gerar(usuario_id: int, empresa_id: int) -> str:
    return _jwt({"sub": str(usuario_id), "emp": empresa_id}, config().jwt_horas * 3600)


def jwt_gerar_suporte(usuario_id: int, empresa_id: int, suporte_id: int, suporte_nome: str) -> str:
    """Sessão de suporte: alguém da Vantia usando a conta do cliente. Vale 1 hora."""
    return _jwt({"sub": str(usuario_id), "emp": empresa_id, "sup": suporte_id, "supNome": suporte_nome}, 3600)


def jwt_gerar_desafio(usuario_id: int) -> str:
    """Passo intermediário do login com verificação em duas etapas: só serve para mandar o código (5 min)."""
    return _jwt({"sub": str(usuario_id), "etapa": "2fa"}, 300)


def jwt_ler_desafio(token: str) -> int:
    c = jwt_ler(token)
    if c.get("etapa") != "2fa":
        raise ValueError("não é desafio")
    return int(c["sub"])


def jwt_gerar_operador(operador_id: int) -> str:
    """Sessão do Console Vantia (equipe da Vantia, fora das empresas)."""
    return _jwt({"sub": str(operador_id), "op": True}, config().jwt_horas * 3600)


def jwt_gerar_etapa_operador(operador_id: int, etapa: str) -> str:
    """Passo intermediário do login do Console (etapa = "op-2fa" ou "op-configurar"), vale 10 minutos."""
    return _jwt({"sub": str(operador_id), "etapa": etapa}, 600)


def jwt_ler_etapa_operador(token: str, etapa: str) -> int:
    c = jwt_ler(token)
    if c.get("etapa") != etapa:
        raise ValueError("etapa errada")
    return int(c["sub"])


def jwt_ler(token: str) -> dict:
    """Lança exceção se o token for inválido ou estiver vencido."""
    return pyjwt.decode(token, config().jwt_secret, algorithms=["HS256"])


# ---------------------------------------------------------------- cofre (AES-256-GCM)

_PREFIXO = "v1:"


def _chave_cofre() -> bytes:
    return hashlib.sha256(config().cofre_chave.encode()).digest()


def cifrar(texto: str | None) -> str | None:
    """Cifra um segredo para guardar no banco. Mesmo formato do sistema anterior (v1:base64(iv+cifrado))."""
    if not texto:
        return None
    iv = os.urandom(12)
    return _PREFIXO + base64.b64encode(iv + AESGCM(_chave_cofre()).encrypt(iv, texto.encode(), None)).decode()


def decifrar(guardado: str | None) -> str | None:
    if not guardado:
        return None
    if not guardado.startswith(_PREFIXO):
        raise RuntimeError("Segredo em formato desconhecido.")
    try:
        tudo = base64.b64decode(guardado[len(_PREFIXO):])
        return AESGCM(_chave_cofre()).decrypt(tudo[:12], tudo[12:], None).decode()
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("Não foi possível abrir o segredo (a chave do cofre mudou?).") from e


def aleatorio(n_bytes: int) -> str:
    """Texto aleatório seguro para links e chaves (base64url, sem padding)."""
    return base64.urlsafe_b64encode(os.urandom(n_bytes)).decode().rstrip("=")


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ---------------------------------------------------------------- TOTP (RFC 6238)


def totp_novo_segredo() -> str:
    return base64.b32encode(os.urandom(20)).decode().rstrip("=")


def totp_uri(segredo: str, conta: str, emissor: str) -> str:
    return (f"otpauth://totp/{quote(emissor + ':' + conta, safe='')}?secret={segredo}"
            f"&issuer={quote(emissor, safe='')}&algorithm=SHA1&digits=6&period=30")


def totp_gerar(segredo: str, passo: int) -> str:
    s = segredo.replace("=", "").replace(" ", "").upper()
    chave = base64.b32decode(s + "=" * (-len(s) % 8))
    h = hmac.new(chave, struct.pack(">Q", passo), hashlib.sha1).digest()
    o = h[-1] & 0x0F
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def totp_agora(segredo: str) -> str:
    return totp_gerar(segredo, int(time.time()) // 30)


def totp_confere(segredo: str | None, codigo: str | None, segundos: int | None = None) -> bool:
    """Aceita o código anterior e o seguinte (relógio do celular adiantado ou atrasado)."""
    if not segredo or codigo is None:
        return False
    c = re.sub(r"\s", "", codigo)
    if not re.fullmatch(r"\d{6}", c):
        return False
    passo = (int(time.time()) if segundos is None else segundos) // 30
    return any(hmac.compare_digest(totp_gerar(segredo, passo + d), c) for d in (-1, 0, 1))


# ---------------------------------------------------------------- limite de tentativas


class LimiteDeTentativas:
    """Bloqueia uma chave (e-mail, por exemplo) depois de 5 falhas em 15 minutos.

    Fica na memória de cada processo da API. Com várias réplicas, o limite real é 5 por réplica.
    VANTIA_LIMITE_TENTATIVAS=false desliga a trava (uso local; em produção deixe ligada).
    """

    MAXIMO = 5
    JANELA = 15 * 60

    def __init__(self):
        import os
        self.ligado = os.environ.get("VANTIA_LIMITE_TENTATIVAS", "true").strip().lower() != "false"
        self._falhas: dict[str, deque[float]] = {}
        self._trava = threading.Lock()

    def _limpar(self, f: deque[float]) -> None:
        corte = time.time() - self.JANELA
        while f and f[0] < corte:
            f.popleft()

    def bloqueado(self, chave: str) -> bool:
        if not self.ligado:
            return False
        with self._trava:
            f = self._falhas.get(chave)
            if f is None:
                return False
            self._limpar(f)
            return len(f) >= self.MAXIMO

    def registrar_falha(self, chave: str) -> None:
        with self._trava:
            f = self._falhas.setdefault(chave, deque())
            self._limpar(f)
            f.append(time.time())

    def limpar_falhas(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)


limite = LimiteDeTentativas()
