"""O usuário logado (/api/eu: seus dados, a empresa dele, senha e verificação em duas etapas) e os
usuários da empresa (/api/usuarios)."""
from vantia.modelos import Papel
from vantia.modulos.auth import dois_fatores
from vantia.modulos.empresa import servico as empresas
from vantia.modulos.usuario import servico
from vantia.nucleo.acesso import Escopo, eu
from vantia.nucleo.comum import Req, email_valido, exigir, max_tam
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r_eu = Rotas("/api/eu")
r = Rotas("/api/usuarios")

# Ações de posse da conta (usuários, senhas, 2FA) são do administrador do cliente: a sessão de
# suporte da Vantia recebe 403 nelas (parâmetro sem_suporte de nucleo/rotas.py).
_SUPORTE_2FA = "ligar nem desligar a verificação em duas etapas de ninguém"


class NomeReq(Req):
    nome: str | None = None


class SenhaReq(Req):
    atual: str | None = None
    nova: str | None = None


class CodigoReq(Req):
    codigo: str | None = None


class SenhaConfirmaReq(Req):
    senha: str | None = None


class NovoUsuarioReq(Req):
    nome: str | None = None
    email: str | None = None
    papel: str | None = None


class AtualizarUsuarioReq(Req):
    """gestorId: gestor do time (0 = tirar do time; vazio = não muda)."""

    nome: str | None = None
    papel: str | None = None
    ativo: bool | None = None
    gestor_id: int | None = None


def _papel(valor: str | None) -> Papel | None:
    """Papel desconhecido é corpo malformado (400 "Dados inválidos."), como no Java."""
    if valor is None:
        return None
    try:
        return Papel[valor]
    except KeyError:
        raise invalido("Dados inválidos.") from None


# ---------------------------------------------------------------- /api/eu


@r_eu.get("")
def eu_():
    """suporteVantia: nome de quem da Vantia está na conta como suporte (mostra a faixa "voltar")."""
    return {"usuario": servico.eu(), "empresa": empresas.minha(), "suporteVantia": eu().suporte_vantia}


@r_eu.put("", sem_suporte="alterar o perfil do administrador")
def alterar_nome(req: NomeReq):
    exigir(req.nome, "Informe o nome.")
    max_tam(req.nome, 120, "Nome muito longo.")
    return servico.alterar_meu_nome(req.nome)


@r_eu.post("/2fa", sem_suporte=_SUPORTE_2FA)
def iniciar_2fa():
    return dois_fatores.iniciar()


@r_eu.post("/2fa/ativar", sem_suporte=_SUPORTE_2FA)
def ativar_2fa(req: CodigoReq):
    exigir(req.codigo, "Digite o código do app.")
    return dois_fatores.ativar(req.codigo)


@r_eu.post("/2fa/desativar", sem_suporte=_SUPORTE_2FA)
def desativar_2fa(req: SenhaConfirmaReq):
    """Devolve o token novo: desligar encerra as outras sessões e esta continua com ele."""
    return {"ok": True, **dois_fatores.desativar(req.senha)}


@r_eu.put("/senha", sem_suporte="trocar a senha de ninguém")
def trocar_senha(req: SenhaReq):
    exigir(req.atual, "Informe a senha atual.")
    exigir(req.nova, "Informe a nova senha.")
    # Trocar a senha encerra as outras sessões; a desta tela continua com o token devolvido.
    return {"ok": True, "token": servico.trocar_minha_senha(req.atual, req.nova)}


# ---------------------------------------------------------------- /api/usuarios


@r.get("", papeis=("ADMIN", "GESTOR"))
def listar():
    return servico.listar()


@r.get("/resumo")
def resumo():
    """Nomes dos usuários ativos, para escolher responsável e filtrar (qualquer papel)."""
    # Gestor com time só escolhe/filtra pessoas da própria equipe.
    escopo = Escopo.visivel()
    return [{"id": u["id"], "nome": u["nome"]} for u in servico.listar() if u["ativo"] and escopo.inclui(u["id"])]


@r.post("", status=201, papeis=("ADMIN",), sem_suporte="criar usuários")
def criar(req: NovoUsuarioReq):
    papel = _papel(req.papel)
    exigir(req.nome, "Informe o nome.")
    max_tam(req.nome, 120, "Nome muito longo.")
    exigir(req.email, "Informe o e-mail.")
    email_valido(req.email)
    max_tam(req.email, 160, "E-mail muito longo.")
    exigir(papel, "Escolha o papel.")
    return servico.criar(req.nome, req.email, papel)


@r.put("/{id}", papeis=("ADMIN",), sem_suporte="editar, desativar ou trocar o papel de usuários")
def atualizar(id: int, req: AtualizarUsuarioReq):
    papel = _papel(req.papel)
    max_tam(req.nome, 120, "Nome muito longo.")
    servico.atualizar(id, req.nome, papel, req.ativo)
    return servico.definir_gestor(id, req.gestor_id)


@r.delete("/{id}/2fa", papeis=("ADMIN",), sem_suporte=_SUPORTE_2FA)
def desligar_2fa(id: int):
    """Administrador desliga a verificação em duas etapas de quem perdeu o celular."""
    dois_fatores.desativar_de(id)


@r.post("/{id}/redefinir-senha", papeis=("ADMIN",), sem_suporte="redefinir senhas nem gerar senha provisória")
def redefinir_senha(id: int):
    return {"senhaProvisoria": servico.redefinir_senha(id)}
