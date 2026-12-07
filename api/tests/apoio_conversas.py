"""Apoio dos testes de conversas: a Meta (WhatsApp) e o serviço de push dos navegadores de mentira,
e o lado do navegador na criptografia do Web Push."""
from __future__ import annotations

import hashlib
import hmac
import json
import struct
import time

import httpx
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from vantia.modulos.push import webpush


class MetaFalsa:
    """No lugar de whatsapp._pedir: guarda os pedidos e responde como a Meta dos testes do sistema anterior."""

    def __init__(self):
        self.pedidos: list[str] = []

    def __call__(self, metodo, url, *, token, corpo=None, limite=20.0):
        texto = "" if corpo is None else json.dumps(corpo, ensure_ascii=False, separators=(",", ":"))
        self.pedidos.append(f"{metodo} {url} Bearer {token} {texto}")
        if metodo == "GET":
            return httpx.Response(200, json={"display_phone_number": "+55 11 4000-0000", "verified_name": "Loja Teste"})
        if "5511911112222" in texto:
            return httpx.Response(400, json={"error": {"code": 131047, "message": "Re-engagement"}})
        return httpx.Response(200, json={"messages": [{"id": f"wamid.TESTE{len(self.pedidos)}"}]})


class PushFalso:
    """No lugar de push.servico._postar: guarda o que iria para o serviço de push. Endpoint com "sumiu" responde 410."""

    def __init__(self):
        self.recebidos: list[tuple[str, dict, bytes]] = []

    def __call__(self, endpoint, corpo, cabecalhos):
        self.recebidos.append((endpoint, cabecalhos, corpo))
        return httpx.Response(410 if "sumiu" in endpoint else 201)

    def esperar(self, trecho: str):
        for _ in range(100):
            for r in list(self.recebidos):
                if trecho in r[0]:
                    return r
            time.sleep(0.05)
        raise AssertionError(f"Nenhum aviso chegou em {trecho}")


def assinar(segredo: str, corpo: str) -> str:
    return "sha256=" + hmac.new(segredo.encode(), corpo.encode(), hashlib.sha256).hexdigest()


def _hmac(chave: bytes, dados: bytes) -> bytes:
    return hmac.new(chave, dados, hashlib.sha256).digest()


def decifrar(corpo: bytes, aparelho: webpush.Chaves, auth: bytes) -> str:
    """O lado do navegador (RFC 8291): decifra o corpo com a chave privada do aparelho."""
    salt = corpo[:16]
    (_tamanho_registro,) = struct.unpack(">I", corpo[16:20])
    n = corpo[20]
    as_pub = corpo[21:21 + n]
    cifrado = corpo[21 + n:]
    ecdh = aparelho.privada.exchange(ec.ECDH(), webpush.de_bruta(as_pub))
    prk_key = _hmac(auth, ecdh)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + aparelho.publica_bruta() + as_pub + b"\x01")[:32]
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    claro = AESGCM(cek).decrypt(nonce, cifrado, None).rstrip(b"\x00")
    assert claro[-1] == 2  # delimitador do último registro
    return claro[:-1].decode()
