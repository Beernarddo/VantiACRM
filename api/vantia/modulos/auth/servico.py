"""Cadastro de conta, login (com verificação em duas etapas) e "esqueci minha senha". São as
operações que rodam como SISTEMA (enxergando todas as empresas), porque ainda não se sabe de
qual empresa a pessoa é.

Sessão devolvida: {"token", "trocarSenha", "desafio"}. Quando a pessoa tem verificação em duas
etapas, o login devolve só o desafio, e o token sai em /entrar/2fa com o código do app.
"""
from __future__ import annotations

import datetime as dt
from contextlib import contextmanager

from sqlalchemy import select, text

from vantia.config import config
from vantia.modelos import Empresa, Papel, Segmento, Usuario
from vantia.modulos.auditoria import servico as auditoria
from vantia.modulos.auth import dois_fatores
from vantia.modulos.comum import email as correio
from vantia.modulos.empresa import servico as empresas
from vantia.modulos.funil import servico as funil
from vantia.modulos.perda import servico as motivos_perda
from vantia.nucleo import seguranca
from vantia.nucleo.comum import agora, hoje
from vantia.nucleo.db import SISTEMA, como_sistema, db, empresa_atual
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.seguranca import limite

_MSG_BLOQUEADA = "Acesso desativado. Fale com o administrador da sua empresa."
_MSG_TENTATIVAS = "Muitas tentativas. Espere 15 minutos e tente de novo."


@contextmanager
def _sistema():
    """Transação como SISTEMA: a corrente, se já for (Console), ou uma própria."""
    if empresa_atual() == SISTEMA:
        yield db()
    else:
        with como_sistema() as s:
            yield s


def _sessao(token: str | None, trocar_senha: bool, desafio: str | None = None) -> dict:
    return {"token": token, "trocarSenha": trocar_senha, "desafio": desafio}


def _por_email(email_norm: str | None) -> Usuario | None:
    return db().execute(select(Usuario).where(Usuario.email == email_norm)).scalars().first()


# ---------------------------------------------------------------- cadastro


def cadastrar(nome_empresa: str, nome: str, email: str, senha: str, segmento: str | None = None) -> dict:
    """segmento = modelo de partida (Segmento); vazio = Assinatura, o desenho original."""
    seguranca.validar_senha(senha)
    dias = config().teste_dias
    ate = hoje() + dt.timedelta(days=dias)
    with _sistema() as s:
        admin = _criar_empresa_com_admin(nome_empresa, nome, email, seguranca.hash_senha(senha), False, segmento)
        # Conta criada pelo site entra no plano de cadastro (padrão: Completo) em teste grátis
        # por tantos dias (0 = sem teste).
        s.execute(text("update empresas set plano_id = (select id from planos where nome = :p) where id = :i"),
                  {"p": config().plano_cadastro, "i": admin.empresa_id})
        if dias > 0:
            s.execute(text("update empresas set teste_ate = :d where id = :i"), {"d": ate, "i": admin.empresa_id})
        else:
            s.execute(text("update empresas set pago_desde = :d where id = :i"), {"d": hoje(), "i": admin.empresa_id})
    auditoria.registrar(admin.empresa_id, admin.id, admin.nome, "CONTA_CRIADA",
                        f"Cadastro pelo site, em teste grátis até {ate:%d/%m/%Y}" if dias > 0 else "Cadastro pelo site")
    return _sessao(seguranca.jwt_gerar(admin.id, admin.empresa_id), False)


def criar_conta_cliente(nome_empresa: str, nome: str, email: str, segmento: str | None, plano_id: int | None) -> dict:
    """A Vantia cria a conta do cliente (Console): admin com senha provisória.
    Devolve {empresaId, usuarioId, email, senhaProvisoria}."""
    provisoria = seguranca.senha_provisoria()
    with _sistema() as s:
        admin = _criar_empresa_com_admin(nome_empresa, nome, email, seguranca.hash_senha(provisoria), True, segmento)
        s.execute(text("update empresas set plano_id = :p where id = :i"), {"p": plano_id, "i": admin.empresa_id})
    return {"empresaId": admin.empresa_id, "usuarioId": admin.id, "email": admin.email, "senhaProvisoria": provisoria}


def _criar_empresa_com_admin(nome_empresa: str, nome: str, email: str, hash_: str, provisoria: bool,
                             segmento: str | None) -> Usuario:
    """Precisa de uma transação como SISTEMA aberta."""
    seg = Segmento.de(segmento)
    if seg is None:
        raise invalido("Tipo de negócio inválido.")
    email_norm = Usuario.normalizar_email(email)
    if _por_email(email_norm) is not None:
        raise conflito("Este e-mail já tem uma conta. Entre com ele.")
    empresa = Empresa(nome=nome_empresa.strip())
    empresas.aplicar(empresa, seg)
    db().add(empresa)
    db().flush()
    admin = Usuario(nome=nome.strip(), email=email_norm, senha_hash=hash_, papel=Papel.ADMIN, empresa_id=empresa.id,
                    trocar_senha=provisoria, ultimo_acesso=None if provisoria else agora())
    db().add(admin)
    db().flush()
    funil.criar_padrao(empresa.id, seg.etapas)
    motivos_perda.criar_padrao(empresa.id, seg.motivos_perda)
    return admin


# ---------------------------------------------------------------- login


def entrar(email: str, senha: str) -> dict:
    email_norm = Usuario.normalizar_email(email)
    if limite.bloqueado(email_norm):
        raise NegocioException(429, _MSG_TENTATIVAS)
    sessao, quem = None, None
    with _sistema():
        u = _por_email(email_norm)
        # Com e-mail inexistente confere contra um hash de mentira: a resposta demora o mesmo.
        senha_ok = seguranca.senha_confere(senha, u.senha_hash if u is not None else seguranca.HASH_FALSO)
        if u is not None:
            quem = (u.empresa_id, u.id, u.nome)
            if senha_ok:
                _exigir_ativo(u)
                if u.totp_ativo:
                    sessao = _sessao(None, False, seguranca.jwt_gerar_desafio(u.id))
                else:
                    u.ultimo_acesso = agora()
                    sessao = _sessao(seguranca.jwt_gerar(u.id, u.empresa_id), u.trocar_senha)
    if sessao is None:
        limite.registrar_falha(email_norm)
        if quem is not None:
            auditoria.registrar(*quem, "LOGIN_FALHOU", None)
        raise NegocioException(401, "E-mail ou senha incorretos.")
    limite.limpar_falhas(email_norm)
    if sessao["token"] is not None:
        auditoria.registrar(*quem, "LOGIN", None)
    return sessao


def entrar_com_codigo(desafio: str, codigo: str) -> dict:
    """Segundo passo: o código do app autenticador (ou um código de recuperação)."""
    try:
        usuario_id = seguranca.jwt_ler_desafio(desafio)
    except Exception:  # noqa: BLE001
        raise NegocioException(401, "O tempo para digitar o código acabou. Entre de novo.") from None
    chave = f"2fa:{usuario_id}"
    if limite.bloqueado(chave):
        raise NegocioException(429, _MSG_TENTATIVAS)
    sessao, quem = None, None
    with _sistema() as s:
        u = s.get(Usuario, usuario_id)
        if u is not None:
            _exigir_ativo(u)
            quem = (u.empresa_id, u.id, u.nome)
            if dois_fatores.confere(u, codigo):
                u.ultimo_acesso = agora()
                sessao = _sessao(seguranca.jwt_gerar(u.id, u.empresa_id), u.trocar_senha)
    if quem is None:
        raise NegocioException(401, "Entre de novo.")
    if sessao is None:
        limite.registrar_falha(chave)
        auditoria.registrar(*quem, "LOGIN_2FA_FALHOU", None)
        raise NegocioException(401, "Código não confere.")
    limite.limpar_falhas(chave)
    auditoria.registrar(*quem, "LOGIN", "Com verificação em duas etapas")
    return sessao


def _exigir_ativo(u: Usuario) -> None:
    e = db().get(Empresa, u.empresa_id)
    if e is None or not e.ativa:
        raise NegocioException(403, f"Conta suspensa: {e.bloqueio_motivo}. Fale com a Vantia Tech."
                               if e is not None and e.bloqueio_motivo is not None else _MSG_BLOQUEADA)
    if not u.ativo:
        raise NegocioException(403, _MSG_BLOQUEADA)


# ---------------------------------------------------------------- esqueci minha senha


def esqueci_senha(email_informado: str | None) -> None:
    """Sempre responde igual (não revela se o e-mail existe). O link vale 1 hora e uma vez."""
    email_norm = Usuario.normalizar_email(email_informado)
    if not email_norm:
        return
    chave = f"esqueci:{email_norm}"
    if limite.bloqueado(chave):
        return
    limite.registrar_falha(chave)  # no máximo 5 links a cada 15 minutos por e-mail
    token = seguranca.aleatorio(32)
    with _sistema() as s:
        u = _por_email(email_norm)
        if u is None or not u.ativo:
            return
        e = s.get(Empresa, u.empresa_id)
        if e is None or not e.ativa:
            return
        s.execute(text("update senha_tokens set usado_em = :a where usuario_id = :u and usado_em is null"),
                  {"a": agora(), "u": u.id})
        s.execute(text("insert into senha_tokens (usuario_id, hash, expira_em, criado_em) values (:u, :h, :x, :a)"),
                  {"u": u.id, "h": seguranca.sha256_hex(token), "x": agora() + dt.timedelta(hours=1), "a": agora()})
    link = config().url_publica.rstrip("/") + "/#/redefinir/" + token
    correio.enviar(correio.Email(
        u.email, "Vantia CRM: crie uma nova senha",
        f"Olá, {u.nome.split(' ')[0]}.\n\nRecebemos um pedido para trocar a senha da sua conta no Vantia CRM.\n"
        f"Para criar uma nova senha, abra o link abaixo (vale por 1 hora):\n\n{link}"
        "\n\nSe não foi você, ignore este e-mail: sua senha continua a mesma.", None, "Vantia CRM"))
    auditoria.registrar(u.empresa_id, u.id, u.nome, "SENHA_ESQUECIDA", None)


def redefinir_senha(token: str | None, nova: str) -> None:
    seguranca.validar_senha(nova)
    with _sistema() as s:
        usuario_id = s.execute(text(
            "select usuario_id from senha_tokens where hash = :h and usado_em is null and expira_em > :a"),
            {"h": seguranca.sha256_hex(token or ""), "a": agora()}).scalars().first()
        if usuario_id is None:
            raise invalido('Este link já foi usado ou venceu. Peça um novo em "Esqueci minha senha".')
        u = s.get(Usuario, usuario_id)
        if u is None:
            raise NegocioException.nao_encontrado("Usuário")
        _exigir_ativo(u)
        u.senha_hash = seguranca.hash_senha(nova)
        u.trocar_senha = False
        s.execute(text("update senha_tokens set usado_em = :a where usuario_id = :u and usado_em is null"),
                  {"a": agora(), "u": usuario_id})
    limite.limpar_falhas(u.email)
    auditoria.registrar(u.empresa_id, u.id, u.nome, "SENHA_REDEFINIDA", None)


# ---------------------------------------------------------------- suporte da Vantia


def entrar_como_suporte(empresa_id: int, operador_id: int, operador_nome: str) -> dict:
    """Token de 1 hora como o administrador mais antigo da empresa, marcado como suporte."""
    with _sistema() as s:
        if s.get(Empresa, empresa_id) is None:
            raise NegocioException.nao_encontrado("Conta")
        admin = s.execute(select(Usuario).where(
            Usuario.empresa_id == empresa_id, Usuario.ativo.is_(True), Usuario.papel == Papel.ADMIN)
            .order_by(Usuario.id).limit(1)).scalars().first()
        if admin is None:
            raise conflito("Esta conta não tem administrador ativo.")
    auditoria.registrar(empresa_id, None, f"{operador_nome} (Vantia Tech)", "VANTIA_ACESSO",
                        f"Entrou como {admin.nome} para suporte")
    return _sessao(seguranca.jwt_gerar_suporte(admin.id, empresa_id, operador_id, operador_nome), False)
