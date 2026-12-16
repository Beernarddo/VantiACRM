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


def _custo_bcrypt() -> int:
    """Custo do BCrypt para senhas NOVAS (padrão 12). VANTIA_BCRYPT_CUSTO aceita de 10 a 15; os hashes
    antigos (custo 10) continuam valendo e são refeitos no próximo login da pessoa."""
    try:
        return max(10, min(int(os.environ.get("VANTIA_BCRYPT_CUSTO", "12")), 15))
    except ValueError:
        return 12


def hash_senha(senha: str) -> str:
    # Compatível com o BCrypt do sistema anterior ($2a$/$2b$): contas migradas continuam entrando.
    return bcrypt.hashpw(senha.encode()[:72], bcrypt.gensalt(rounds=_custo_bcrypt())).decode()


def hash_fraco(guardado: str | None) -> bool:
    """O hash guardado foi feito com custo menor que o atual? (refazer quando a senha conferir)"""
    try:
        return guardado is not None and int(guardado.split("$")[2]) < _custo_bcrypt()
    except (IndexError, ValueError):
        return False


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


# VERSÃO DE SESSÃO ("sv"): cada usuário e cada operador tem um número (coluna sessao_versao) que vai
# gravado no token. Trocar/redefinir a senha, ligar/desligar a verificação em duas etapas e desativar
# a pessoa somam 1 nele, e `autenticar` recusa token com número diferente do banco: é assim que essas
# ações derrubam as sessões já abertas. Token antigo, sem "sv", vale como versão 0.


def jwt_gerar(usuario_id: int, empresa_id: int, versao: int = 0) -> str:
    return _jwt({"sub": str(usuario_id), "emp": empresa_id, "sv": int(versao)}, config().jwt_horas * 3600)


def jwt_gerar_suporte(usuario_id: int, empresa_id: int, suporte_id: int, suporte_nome: str, versao_operador: int = 0) -> str:
    """Sessão de suporte: alguém da Vantia usando a conta do cliente. Vale 1 hora, e só enquanto o
    operador ("sup") continuar ativo e com a mesma versão de sessão ("svo")."""
    return _jwt({"sub": str(usuario_id), "emp": empresa_id, "sup": suporte_id, "supNome": suporte_nome,
                 "svo": int(versao_operador)}, 3600)


def jwt_gerar_desafio(usuario_id: int, jti: str) -> str:
    """Passo intermediário do login com verificação em duas etapas: só serve para mandar o código (5 min).
    `jti` identifica este desafio: o banco guarda o último emitido e ele vale uma vez só."""
    return _jwt({"sub": str(usuario_id), "etapa": "2fa", "jti": jti}, 300)


def jwt_ler_desafio(token: str) -> tuple[int, str]:
    """(usuário, jti) do desafio."""
    c = jwt_ler(token)
    if c.get("etapa") != "2fa":
        raise ValueError("não é desafio")
    return int(c["sub"]), str(c["jti"])


def jwt_gerar_operador(operador_id: int, versao: int = 0) -> str:
    """Sessão do Console Vantia (equipe da Vantia, fora das empresas)."""
    return _jwt({"sub": str(operador_id), "op": True, "sv": int(versao)}, config().jwt_horas * 3600)


def jwt_gerar_etapa_operador(operador_id: int, etapa: str, jti: str) -> str:
    """Passo intermediário do login do Console (etapa = "op-2fa" ou "op-configurar"), vale 10 minutos.
    `jti` amarra o passo ao login que o gerou (uso único, guardado no operador)."""
    return _jwt({"sub": str(operador_id), "etapa": etapa, "jti": jti}, 600)


def jwt_ler_etapa_operador(token: str, etapa: str) -> tuple[int, str]:
    c = jwt_ler(token)
    if c.get("etapa") != etapa:
        raise ValueError("etapa errada")
    return int(c["sub"]), str(c["jti"])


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


def mascarar_email(email: str | None) -> str:
    """Para o log: "maria.silva@empresa.com.br" -> "m***@e***.com.br" (dá para reconhecer, não para copiar)."""
    if not email or "@" not in email:
        return "***"
    nome, dominio = email.strip().split("@", 1)
    primeiro, _, resto = dominio.partition(".")
    return f"{nome[:1]}***@{primeiro[:1]}***" + (f".{resto}" if resto else "")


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


def totp_passo(segredo: str | None, codigo: str | None, depois_de: int | None = None, segundos: int | None = None) -> int | None:
    """O passo (janela de 30 s) a que o código pertence, ou None se não confere.

    Aceita o código anterior e o seguinte (relógio do celular adiantado ou atrasado). Com `depois_de`
    (o último passo já aceito para esta pessoa) um código já usado, ou mais antigo, não vale de novo:
    quem chama grava o passo devolvido.
    """
    if not segredo or codigo is None:
        return None
    c = re.sub(r"\s", "", codigo)
    if not re.fullmatch(r"\d{6}", c):
        return None
    passo = (int(time.time()) if segundos is None else segundos) // 30
    achado = None
    for d in (-1, 0, 1):  # sem parar no primeiro: o tempo da conferência não diz qual passo bateu
        if hmac.compare_digest(totp_gerar(segredo, passo + d), c) and achado is None:
            achado = passo + d
    if achado is None or (depois_de is not None and achado <= depois_de):
        return None
    return achado


def totp_confere(segredo: str | None, codigo: str | None, segundos: int | None = None) -> bool:
    """Só confere o código, sem a proteção contra reuso (prefira `totp_passo` no login)."""
    return totp_passo(segredo, codigo, None, segundos) is not None


# ---------------------------------------------------------------- limite de tentativas


class ArmazemEmMemoria:
    """Onde as falhas são contadas. Esta versão guarda na memória DESTE processo.

    ATENÇÃO, VÁRIAS RÉPLICAS: com mais de um processo/contêiner da API cada um conta sozinho (o
    limite real vira "limite x réplicas") e reiniciar zera a contagem. Para rodar com réplicas, troque
    por um armazém comum (tabela no PostgreSQL ou Redis) com estes mesmos três métodos e passe para
    `LimiteDeTentativas(armazem=...)`: nada mais muda.

    Memória limitada: no máximo MAX_CHAVES chaves. Passando disso, saem as vencidas e, se ainda não
    couber, as mais antigas (quem tenta com milhões de e-mails/IPs inventados não enche a memória).
    """

    MAX_CHAVES = 50_000
    _FAXINA_A_CADA = 2_000  # gravações entre uma limpeza geral e outra

    def __init__(self):
        # chave -> (momentos das falhas, janela em segundos)
        self._falhas: dict[str, tuple[deque[float], float]] = {}
        self._trava = threading.Lock()
        self._gravacoes = 0

    @staticmethod
    def _podar(f: deque[float], janela: float, agora: float) -> None:
        while f and f[0] < agora - janela:
            f.popleft()

    def _faxina(self, agora: float) -> None:
        for chave in [k for k, (f, janela) in self._falhas.items() if not f or f[-1] < agora - janela]:
            del self._falhas[chave]
        sobra = len(self._falhas) - self.MAX_CHAVES
        if sobra > 0:  # dict mantém a ordem de criação: saem as chaves mais antigas
            for chave in list(self._falhas)[:sobra]:
                del self._falhas[chave]

    def contar(self, chave: str, janela: float) -> int:
        agora = time.time()
        with self._trava:
            item = self._falhas.get(chave)
            if item is None:
                return 0
            self._podar(item[0], janela, agora)
            if not item[0]:
                del self._falhas[chave]
                return 0
            return len(item[0])

    def somar(self, chave: str, janela: float, teto: int = 1000) -> None:
        agora = time.time()
        with self._trava:
            item = self._falhas.get(chave)
            if item is None:
                item = self._falhas[chave] = (deque(maxlen=teto), janela)
            self._podar(item[0], janela, agora)
            item[0].append(agora)
            self._gravacoes += 1
            if self._gravacoes >= self._FAXINA_A_CADA or len(self._falhas) > self.MAX_CHAVES:
                self._gravacoes = 0
                self._faxina(agora)

    def zerar(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)

    def tamanho(self) -> int:
        with self._trava:
            return len(self._falhas)


def _local(url: str) -> bool:
    from urllib.parse import urlparse

    return (urlparse(url).hostname or "") in ("localhost", "127.0.0.1", "::1")


class LimiteDeTentativas:
    """Freia quem tenta adivinhar senha ou código.

    Cada tentativa errada conta em DUAS chaves:
    - a conta + o IP de onde veio (5 falhas em 15 minutos): errar de outro IP não tranca a pessoa
      no IP dela (antes qualquer um trancava o login de qualquer e-mail);
    - o IP sozinho, com teto maior (30 em 15 minutos): quem testa uma senha em muitos e-mails para.

    O limite por IP só vale para IP da internet (ver acesso.ip_publico). Sem IP conhecido, a primeira
    chave vira "a conta" sozinha, como era antes.

    VANTIA_LIMITE_TENTATIVAS=false desliga a trava, e só quando VANTIA_URL_PUBLICA é localhost (uso
    local): em produção a variável é ignorada. Onde a contagem fica: ver ArmazemEmMemoria.
    """

    MAXIMO = 5
    MAXIMO_POR_IP = 30
    JANELA = 15 * 60

    def __init__(self, armazem=None):
        desligar = os.environ.get("VANTIA_LIMITE_TENTATIVAS", "true").strip().lower() == "false"
        self.ligado = not (desligar and _local(config().url_publica))
        self.armazem = armazem or ArmazemEmMemoria()

    # ---- uma chave qualquer (ex.: "esqueci:email", "cadastro:ip:1.2.3.4")

    def bloqueado(self, chave: str, maximo: int | None = None, janela: float | None = None) -> bool:
        if not self.ligado:
            return False
        return self.armazem.contar(chave, janela or self.JANELA) >= (maximo or self.MAXIMO)

    def registrar_falha(self, chave: str, janela: float | None = None) -> None:
        self.armazem.somar(chave, janela or self.JANELA)

    def limpar_falhas(self, chave: str) -> None:
        self.armazem.zerar(chave)

    # ---- tentativa de entrar: conta + IP, e o IP sozinho

    @staticmethod
    def _chaves(fluxo: str, conta: str, ip: str | None) -> tuple[str, str | None]:
        from vantia.nucleo.acesso import grupo_do_ip, ip_publico

        grupo = grupo_do_ip(ip) if ip_publico(ip) else None
        return f"{fluxo}:{conta}|{grupo or '-'}", (f"{fluxo}:ip:{grupo}" if grupo else None)

    def tentativa_bloqueada(self, fluxo: str, conta: str, ip: str | None) -> bool:
        da_conta, do_ip = self._chaves(fluxo, conta, ip)
        return self.bloqueado(da_conta) or (do_ip is not None and self.bloqueado(do_ip, self.MAXIMO_POR_IP))

    def tentativa_falhou(self, fluxo: str, conta: str, ip: str | None) -> None:
        da_conta, do_ip = self._chaves(fluxo, conta, ip)
        self.registrar_falha(da_conta)
        if do_ip is not None:
            self.registrar_falha(do_ip)

    def tentativa_ok(self, fluxo: str, conta: str, ip: str | None) -> None:
        """Acertou: zera a contagem desta conta neste IP. A do IP sozinho continua (quem acerta uma
        conta no meio de uma varredura não ganha crédito para as outras)."""
        self.limpar_falhas(self._chaves(fluxo, conta, ip)[0])


limite = LimiteDeTentativas()
