"""Trava ÚNICA das chamadas para fora (webhooks, conexões, aviso no celular e SMTP da empresa).

Tudo que sai do servidor para um endereço escolhido pelo cliente passa por aqui. A regra:

- só endereço PÚBLICO: `ipaddress.is_global` (rede interna, loopback, link-local, metadados de nuvem,
  CGNAT 100.64.0.0/10 e as faixas reservadas ficam de fora). IPv6 que embrulha IPv4 (::ffff:a.b.c.d,
  NAT64, 6to4, Teredo) também é recusado;
- o nome é resolvido UMA vez e a conexão é feita NO IP conferido (não há segunda resolução, então o
  DNS não consegue trocar o destino depois da conferência). O nome continua valendo no cabeçalho Host,
  no SNI e na conferência do certificado;
- se o nome resolve para vários IPs e UM deles não é público, o endereço inteiro é recusado;
- não segue redirecionamento, não usa proxy do ambiente e não aceita usuário:senha no endereço;
- a resposta é lida em pedaços, com teto de tamanho e de tempo total.

Desenvolvimento local: VANTIA_WEBHOOK_REDE_INTERNA=1 libera a rede interna (a conexão continua sendo
feita no IP resolvido). EM PRODUÇÃO ESSA VARIÁVEL FICA VAZIA.

"Não existe" e "é da rede interna" respondem com a MESMA mensagem: quem testa endereços não consegue
descobrir os nomes internos do servidor.
"""
from __future__ import annotations

import ipaddress
import os
import smtplib
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

from vantia.nucleo.erros import invalido

MSG_ENDERECO = "Esse endereço não existe ou não é público. Use um endereço público da internet."
MSG_FORMATO = "Informe um endereço completo, começando com https://"
PORTAS_SMTP = (25, 465, 587, 2525)

# Faixas IPv6 que carregam um IPv4 dentro (o destino real seria o IPv4 embutido) e que `is_global` deixa passar.
_EMBRULHOS_V6 = tuple(ipaddress.ip_network(n) for n in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32"))


class RespostaGrande(Exception):
    """A resposta passou do teto de tamanho."""


def rede_interna_liberada() -> bool:
    """Só para desenvolvimento local (lida a cada chamada: os testes ligam e desligam)."""
    return os.environ.get("VANTIA_WEBHOOK_REDE_INTERNA", "") == "1"


@dataclass(frozen=True)
class Destino:
    """Endereço já conferido: o nome que o cliente informou e o IP em que a conexão será feita."""

    esquema: str
    host: str
    porta: int
    ip: str


def ip_publico(ip: str) -> bool:
    """O IP é da internet pública? (texto no formato canônico, como o getaddrinfo devolve)"""
    try:
        a = ipaddress.ip_address(ip.split("%", 1)[0])  # sem a zona do link-local (fe80::1%eth0)
    except ValueError:
        return False
    if isinstance(a, ipaddress.IPv6Address):
        if a.ipv4_mapped is not None:
            a = a.ipv4_mapped
        elif any(a in n for n in _EMBRULHOS_V6):
            return False
    return bool(a.is_global) and not (a.is_multicast or a.is_reserved or a.is_loopback or a.is_link_local or a.is_unspecified)


def resolver(host: str, porta: int) -> str:
    """Resolve o nome UMA vez, confere TODOS os IPs e devolve o que será usado na conexão."""
    try:
        ips = list(dict.fromkeys(i[4][0] for i in socket.getaddrinfo(host, porta, type=socket.SOCK_STREAM)))
    except (OSError, UnicodeError):
        raise invalido(MSG_ENDERECO) from None
    if not ips:
        raise invalido(MSG_ENDERECO)
    if not rede_interna_liberada() and not all(ip_publico(ip) for ip in ips):
        raise invalido(MSG_ENDERECO)
    # IPv4 primeiro: é o que sai de qualquer servidor.
    return sorted(ips, key=lambda ip: ":" in ip)[0]


def _ip_do(host: str, porta: int, ao_salvar: bool) -> str:
    """No cadastro, com a rede interna liberada (desenvolvimento e testes), o nome nem precisa existir ainda.
    Na hora de chamar, e sempre em produção, o nome é resolvido e conferido."""
    return "" if ao_salvar and rede_interna_liberada() else resolver(host, porta)


def conferir_url(url: str | None, *, so_https: bool = False, ao_salvar: bool = False) -> Destino:
    """Confere o endereço (esquema, sem usuário:senha, IP público) e devolve o destino com o IP fixado.
    `ao_salvar=True` é para a validação do cadastro (ver `_ip_do`)."""
    try:
        p = urlsplit((url or "").strip())
        host, porta = p.hostname, p.port
    except ValueError:
        raise invalido(MSG_FORMATO) from None
    if p.scheme not in ("http", "https") or not host:
        raise invalido(MSG_FORMATO)
    if so_https and p.scheme != "https":
        raise invalido("O endereço precisa começar com https://")
    if p.username is not None or p.password is not None:
        raise invalido("O endereço não pode trazer usuário e senha (usuario:senha@). Use o campo próprio para a chave.")
    porta = porta or (443 if p.scheme == "https" else 80)
    return Destino(p.scheme, host, porta, _ip_do(host, porta, ao_salvar))


def conferir_host(host: str | None, porta: int | None, *, portas: tuple[int, ...] | None = None, ao_salvar: bool = False) -> Destino:
    """Para o que não é URL (servidor SMTP): nome + porta. `portas` limita as portas aceitas."""
    h = (host or "").strip()
    if not h or any(c in h for c in "/@\\ \t\r\n") or h.startswith("["):
        raise invalido("Informe só o nome do servidor (ex.: smtp.suaempresa.com.br).")
    if porta is None or not 0 < porta < 65536 or (portas is not None and porta not in portas):
        raise invalido("Porta não aceita. Use " + ", ".join(str(x) for x in (portas or PORTAS_SMTP)) + ".")
    return Destino("smtp", h, porta, _ip_do(h, porta, ao_salvar))


def mesma_origem(a: str, b: str) -> bool:
    """Os dois endereços têm o mesmo esquema, o mesmo nome e a mesma porta?"""
    def origem(u: str):
        p = urlsplit(u)
        return p.scheme, (p.hostname or "").lower(), p.port or (443 if p.scheme == "https" else 80)

    try:
        return origem(a) == origem(b)
    except ValueError:
        return False


# ---------------------------------------------------------------- HTTP


class _TransporteFixo(httpx.HTTPTransport):
    """Conecta no IP já conferido. O nome continua no cabeçalho Host (posto pelo httpx ao montar o pedido),
    no SNI e na conferência do certificado (`sni_hostname`)."""

    def __init__(self, ip: str, origem: tuple[str, bytes, int | None]):
        super().__init__(retries=0, trust_env=False)
        self._ip = ip
        self._origem = origem

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        u = request.url
        # Só o destino conferido: outro nome ou porta (não deveria acontecer, não seguimos redirecionamento) é recusado.
        if (u.scheme, u.raw_host, u.port) != self._origem:
            raise httpx.ConnectError("destino diferente do conferido")
        request.extensions = {**request.extensions, "sni_hostname": u.raw_host.decode("ascii")}
        request.url = u.copy_with(host=self._ip)
        return super().handle_request(request)


def pedir(metodo: str, url: str, *, cabecalhos: dict | None = None, conteudo: bytes | None = None, json: object | None = None,
          tempo: float = 15.0, tempo_total: float | None = None, max_resposta: int = 1024 * 1024, cortar: bool = False,
          so_https: bool = False, destino: Destino | None = None) -> httpx.Response:
    """A porta de saída HTTP. Lança NegocioException(400) se o endereço não puder ser chamado, as exceções
    do httpx em falha de rede e RespostaGrande se o corpo passar de `max_resposta` (com `cortar=True`,
    devolve só o começo; `max_resposta=0` não lê o corpo)."""
    d = destino or conferir_url(url, so_https=so_https)
    fim = time.monotonic() + (tempo_total if tempo_total is not None else tempo * 2)
    u = httpx.URL(url.strip())
    with httpx.Client(transport=_TransporteFixo(d.ip, (u.scheme, u.raw_host, u.port)), timeout=httpx.Timeout(tempo, connect=min(tempo, 10.0)),
                      follow_redirects=False, trust_env=False) as c:
        kw: dict = {"headers": cabecalhos or {}}
        if json is not None:
            kw["json"] = json
        elif conteudo is not None:
            kw["content"] = conteudo
        with c.stream(metodo, u, **kw) as r:
            partes: list[bytes] = []
            total = 0
            if max_resposta > 0:
                for bloco in r.iter_bytes(64 * 1024):
                    if time.monotonic() > fim:
                        raise httpx.ReadTimeout("tempo total esgotado")
                    if total + len(bloco) > max_resposta:
                        if not cortar:
                            raise RespostaGrande()
                        partes.append(bloco[:max_resposta - total])
                        break
                    partes.append(bloco)
                    total += len(bloco)
            # O corpo já veio descomprimido: os cabeçalhos de tamanho/compressão não valem mais.
            cab = [(k, v) for k, v in r.headers.multi_items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")]
            return httpx.Response(r.status_code, headers=cab, content=b"".join(partes), request=r.request)


# ---------------------------------------------------------------- SMTP


class _SmtpFixo(smtplib.SMTP):
    """SMTP que conecta no IP conferido; o nome fica para o TLS (SNI e certificado). Porta 465 = TLS desde o começo."""

    def __init__(self, destino: Destino, timeout: float):
        self._destino = destino
        self._contexto = ssl.create_default_context()
        super().__init__(destino.host, destino.porta, timeout=timeout)

    def _get_socket(self, host, port, timeout):  # noqa: ANN001  assinatura do smtplib
        s = socket.create_connection((self._destino.ip, self._destino.porta), timeout)
        if self._destino.porta == 465:
            s = self._contexto.wrap_socket(s, server_hostname=self._destino.host)
        return s

    def proteger(self) -> None:
        """STARTTLS conferindo o certificado pelo nome (na 465 a conexão já nasceu protegida)."""
        if self._destino.porta != 465:
            self.starttls(context=self._contexto)
            self.ehlo()

    @property
    def protegido(self) -> bool:
        return isinstance(self.sock, ssl.SSLSocket)


def conectar_smtp(host: str | None, porta: int | None, *, tempo: float = 10.0) -> _SmtpFixo:
    """Conexão SMTP com o servidor da EMPRESA: host público, porta de e-mail e IP fixado."""
    # No desenvolvimento local (rede interna liberada) a porta é livre: servidor de e-mail de teste na 1025, por exemplo.
    return _SmtpFixo(conferir_host(host, porta, portas=None if rede_interna_liberada() else PORTAS_SMTP), tempo)


__all__ = ["Destino", "MSG_ENDERECO", "PORTAS_SMTP", "RespostaGrande", "conectar_smtp", "conferir_host",
           "conferir_url", "ip_publico", "mesma_origem", "pedir", "rede_interna_liberada", "resolver"]
