"""Web Push padrão dos navegadores: chaves VAPID (RFC 8292) e conteúdo cifrado com aes128gcm
(RFC 8291 / RFC 8188). Funciona com Chrome, Edge, Firefox e Safari (iOS 16.4+ com o app instalado
na tela inicial).

As chaves ficam guardadas no MESMO formato do sistema anterior (as inscrições dos aparelhos são
presas à chave pública, então ela não pode mudar): privada em PKCS#8 (DER) em base64 comum; pública
como ponto não comprimido (0x04 || X || Y, 65 bytes) em base64url sem preenchimento.
"""
from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pywebpush import WebPusher


@dataclass(frozen=True)
class Chaves:
    privada: ec.EllipticCurvePrivateKey
    publica: ec.EllipticCurvePublicKey

    def publica_bruta(self) -> bytes:
        return bruta(self.publica)

    def publica_base64(self) -> str:
        return b64(self.publica_bruta())


def gerar() -> Chaves:
    k = ec.generate_private_key(ec.SECP256R1())
    return Chaves(k, k.public_key())


def privada_texto(c: Chaves) -> str:
    """Guarda: privada em PKCS#8 base64; volta com `carregar`."""
    return base64.b64encode(c.privada.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                                    serialization.NoEncryption())).decode()


def carregar(privada_pkcs8: str, publica_b64: str) -> Chaves:
    try:
        pri = serialization.load_der_private_key(base64.b64decode(privada_pkcs8), password=None)
        if not isinstance(pri, ec.EllipticCurvePrivateKey):
            raise ValueError("não é chave de curva elíptica")
        return Chaves(pri, de_bruta(de_b64(publica_b64)))
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("Chaves VAPID inválidas.") from e


def bruta(k: ec.EllipticCurvePublicKey) -> bytes:
    """Ponto não comprimido: 0x04 || X(32) || Y(32)."""
    return k.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def de_bruta(b: bytes) -> ec.EllipticCurvePublicKey:
    try:
        if len(b) != 65 or b[0] != 4:
            raise ValueError("chave pública inválida")
        return ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b)
    except Exception as e:  # noqa: BLE001
        raise ValueError("Chave do aparelho inválida.") from e


def cifrar(conteudo: bytes, ua_publica: bytes, auth_secret: bytes) -> bytes:
    """Corpo cifrado (aes128gcm) para o aparelho com a chave p256dh e o segredo auth dados."""
    return WebPusher({"endpoint": "https://aparelho", "keys": {"p256dh": b64(ua_publica), "auth": b64(auth_secret)}}).encode(
        conteudo, content_encoding="aes128gcm")["body"]


def vapid(endpoint: str, chaves: Chaves, contato: str) -> str:
    """Cabeçalho Authorization (VAPID) para o serviço de push do endpoint."""
    u = urlsplit(endpoint)
    aud = f"{u.scheme}://{u.hostname}" + (f":{u.port}" if u.port else "")
    # "aud" é texto, não lista (exigência do VAPID).
    t = jwt.encode({"aud": aud, "exp": int(time.time()) + 12 * 3600, "sub": contato}, chaves.privada, algorithm="ES256",
                   headers={"typ": "JWT"})
    return f"vapid t={t}, k={chaves.publica_base64()}"


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def de_b64(s: str) -> bytes:
    t = s.replace("+", "-").replace("/", "_").replace("=", "")
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))
