"""Usuários da empresa logada (o banco só entrega os da própria empresa)."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from vantia.modelos import Papel, Usuario
from vantia.modulos.auditoria.servico import anotar
from vantia.modulos.plano import servico as planos
from vantia.nucleo import acesso, seguranca
from vantia.nucleo.comum import buscar
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, conflito, invalido
from vantia.nucleo.eventos import publicar


def dto(u: Usuario) -> dict:
    """gestorId: gestor do time desta pessoa (None = sem time)."""
    return {"id": u.id, "nome": u.nome, "email": u.email, "papel": u.papel, "ativo": u.ativo,
            "trocarSenha": u.trocar_senha, "criadoEm": u.criado_em, "ultimoAcesso": u.ultimo_acesso,
            "gestorId": u.gestor_id, "doisFatores": u.totp_ativo, "plataforma": u.plataforma}


def _evento(tipo: str, u: Usuario) -> None:
    publicar(tipo, {"id": u.id, "nome": u.nome, "email": u.email, "papel": u.papel, "ativo": u.ativo})


def _buscar(id_: int | None) -> Usuario:
    return buscar(Usuario, id_, "Usuário")


def listar() -> list[dict]:
    return [dto(u) for u in db().execute(select(Usuario).order_by(Usuario.nome)).scalars()]


def _exigir_vaga() -> None:
    """Limite de usuários ativos do plano da empresa (Console Vantia)."""
    maximo = planos.liberado(acesso.eu().empresa_id).max_usuarios
    if maximo is None:
        return
    ativos = db().execute(select(func.count()).select_from(Usuario).where(Usuario.ativo.is_(True))).scalar_one()
    if ativos >= maximo:
        raise conflito(f"O plano da sua empresa permite até {maximo} usuários ativos. "
                       "Desative alguém ou fale com a Vantia Tech para aumentar.")


def criar(nome: str, email: str, papel: Papel) -> dict:
    """Devolve {usuario, senhaProvisoria}: a senha aparece só agora, para o administrador repassar."""
    _exigir_vaga()
    senha = seguranca.senha_provisoria()
    u = Usuario(nome=nome.strip(), email=email, senha_hash=seguranca.hash_senha(senha), papel=papel, trocar_senha=True)
    try:
        with db().begin_nested():
            db().add(u)
            db().flush()
    except IntegrityError:
        # O e-mail é único no sistema todo, inclusive em outras empresas. A mensagem não diz ONDE ele
        # está em uso, e quem insiste (testar uma lista de e-mails para descobrir clientes) é freado.
        chave = f"email-em-uso:{acesso.eu().empresa_id}"
        seguranca.limite.registrar_falha(chave, 3600)
        if seguranca.limite.bloqueado(chave, 10, 3600):
            raise NegocioException(429, "Muitas tentativas com e-mails que não podem ser usados. Tente de novo em uma hora.") from None
        raise conflito("Este e-mail não pode ser usado aqui. Confira o endereço ou use outro e-mail da pessoa.") from None
    anotar("USUARIO_CRIADO", f"{u.nome} ({u.email}, {papel})")
    _evento("usuario.criado", u)
    return {"usuario": dto(u), "senhaProvisoria": senha}


def definir_gestor(id_: int, gestor_id: int | None) -> dict:
    """Time: gestor_id = id de um gestor ativo, ou 0 para tirar do time. None = não muda."""
    u = _buscar(id_)
    if gestor_id is None:
        return dto(u)
    antes = u.gestor_id
    if gestor_id == 0:
        u.gestor_id = None
    else:
        if gestor_id == u.id:
            raise invalido("A pessoa não pode ser gestora de si mesma.")
        g = _buscar(gestor_id)
        if g.papel != Papel.GESTOR or not g.ativo:
            raise invalido("Escolha um gestor ativo para o time.")
        u.gestor_id = g.id
    if u.gestor_id != antes:
        _evento("usuario.atualizado", u)
    return dto(u)


def atualizar(id_: int, nome: str | None, papel: Papel | None, ativo: bool | None) -> dict:
    u = _buscar(id_)
    era_admin_ativo = u.papel == Papel.ADMIN and u.ativo
    deixa_de_ser_admin = (papel is not None and papel != Papel.ADMIN) or ativo is False

    if u.id == acesso.eu().id and ativo is False:
        raise invalido("Você não pode desativar o seu próprio acesso.")
    if era_admin_ativo and deixa_de_ser_admin:
        # Trava as linhas dos administradores ativos antes de contar: dois administradores se
        # rebaixando ao mesmo tempo passam um de cada vez, e o segundo já não encontra dois.
        admins = db().execute(select(Usuario.id).where(Usuario.papel == Papel.ADMIN, Usuario.ativo.is_(True))
                              .order_by(Usuario.id).with_for_update()).scalars().all()
        db().refresh(u)  # o papel/ativo desta pessoa pode ter mudado enquanto a trava esperava
        if u.papel == Papel.ADMIN and u.ativo and len(admins) <= 1:
            raise invalido("A empresa precisa de pelo menos um administrador ativo.")
    mudou: list[str] = []
    if papel is not None and papel != u.papel:
        mudou.append(f"papel {u.papel} → {papel}")
    if ativo is not None and ativo != u.ativo:
        mudou.append("reativado" if ativo else "desativado")
    if nome is not None and nome.strip() and nome.strip() != u.nome:
        mudou.append("nome")
    if ativo is True and not u.ativo:
        _exigir_vaga()
    if nome is not None and nome.strip():
        u.nome = nome.strip()
    era_gestor_ativo = u.papel == Papel.GESTOR and u.ativo
    desativou = ativo is False and u.ativo
    if papel is not None:
        u.papel = papel
    if ativo is not None:
        u.ativo = ativo
    if desativou:
        # Desativar derruba as sessões: se a pessoa for reativada, entra de novo com a senha.
        u.encerrar_sessoes()
    if era_gestor_ativo and not (u.papel == Papel.GESTOR and u.ativo):
        # Deixou de ser gestor (ou foi desativado): o time dele fica sem gestor, em vez de apontar
        # para alguém que não gerencia mais ninguém.
        for membro in db().execute(select(Usuario).where(Usuario.gestor_id == u.id)).scalars():
            membro.gestor_id = None
            _evento("usuario.atualizado", membro)
    if mudou:
        anotar("USUARIO_ALTERADO", f"{u.nome}: {', '.join(mudou)}")
        _evento("usuario.atualizado", u)
    return dto(u)


def redefinir_senha(id_: int) -> str:
    u = _buscar(id_)
    senha = seguranca.senha_provisoria()
    u.senha_hash = seguranca.hash_senha(senha)
    u.trocar_senha = True
    u.desafio_2fa = None
    u.encerrar_sessoes()  # quem estava logado com a senha antiga cai na hora
    anotar("USUARIO_SENHA", f"Para {u.nome}")
    return senha


def alterar_meu_nome(nome: str) -> dict:
    u = _buscar(acesso.eu().id)
    if nome.strip() != u.nome:
        u.nome = nome.strip()
        _evento("usuario.atualizado", u)
    return dto(u)


def trocar_minha_senha(atual: str, nova: str) -> str:
    """Trocar a senha encerra as outras sessões da pessoa. Devolve o token novo desta sessão (a tela
    que trocou continua logada)."""
    u = _buscar(acesso.eu().id)
    chave = f"senha-atual:{u.id}"
    if seguranca.limite.bloqueado(chave):
        raise NegocioException(429, "Muitas tentativas. Espere 15 minutos e tente de novo.")
    if not seguranca.senha_confere(atual, u.senha_hash):
        seguranca.limite.registrar_falha(chave)  # sessão roubada não fica adivinhando a senha atual
        raise invalido("A senha atual não confere.")
    seguranca.validar_senha(nova)
    if seguranca.senha_confere(nova, u.senha_hash):
        raise invalido("A nova senha precisa ser diferente da atual.")
    seguranca.limite.limpar_falhas(chave)
    u.senha_hash = seguranca.hash_senha(nova)
    u.trocar_senha = False
    u.encerrar_sessoes()
    anotar("SENHA_TROCADA", "As outras sessões foram encerradas")
    return seguranca.jwt_gerar(u.id, u.empresa_id, u.sessao_versao)


def eu() -> dict:
    return dto(_buscar(acesso.eu().id))
