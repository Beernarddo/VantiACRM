"""Rotas sem login: cadastro de conta, login (com segundo passo) e "esqueci minha senha"."""
from vantia.modelos import Segmento
from vantia.modulos.auth import servico
from vantia.nucleo.comum import Req, email_valido, exigir, max_tam
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/publico", acesso="publico", etiqueta="publico")


class CadastroReq(Req):
    empresa: str | None = None
    nome: str | None = None
    email: str | None = None
    senha: str | None = None
    segmento: str | None = None


class EntrarReq(Req):
    email: str | None = None
    senha: str | None = None


class CodigoReq(Req):
    desafio: str | None = None
    codigo: str | None = None


class EsqueciReq(Req):
    email: str | None = None


class RedefinirReq(Req):
    token: str | None = None
    senha: str | None = None


@r.post("/cadastro")
def cadastrar(req: CadastroReq):
    exigir(req.empresa, "Informe o nome da empresa.")
    max_tam(req.empresa, 160, "Nome da empresa muito longo.")
    exigir(req.nome, "Informe seu nome.")
    max_tam(req.nome, 120, "Nome muito longo.")
    exigir(req.email, "Informe seu e-mail.")
    email_valido(req.email)
    max_tam(req.email, 160, "E-mail muito longo.")
    exigir(req.senha, "Informe uma senha.")
    max_tam(req.segmento, 20, "Tipo de negócio inválido.")
    return servico.cadastrar(req.empresa, req.nome, req.email, req.senha, req.segmento)


@r.get("/segmentos")
def segmentos():
    """Modelos de negócio para escolher na criação da conta."""
    return [s.info() for s in Segmento]


@r.post("/entrar")
def entrar(req: EntrarReq):
    exigir(req.email, "Informe seu e-mail.")
    exigir(req.senha, "Informe sua senha.")
    return servico.entrar(req.email, req.senha)


@r.post("/entrar/2fa")
def entrar_com_codigo(req: CodigoReq):
    """Segundo passo do login com verificação em duas etapas."""
    exigir(req.desafio, "Dados inválidos.")
    exigir(req.codigo, "Digite o código.")
    return servico.entrar_com_codigo(req.desafio, req.codigo)


@r.post("/esqueci")
def esqueci(req: EsqueciReq):
    """Sempre 200 (não revela se o e-mail tem conta)."""
    exigir(req.email, "Informe seu e-mail.")
    servico.esqueci_senha(req.email)
    return {"ok": True}


@r.post("/redefinir")
def redefinir(req: RedefinirReq):
    exigir(req.token, "Dados inválidos.")
    exigir(req.senha, "Informe a nova senha.")
    servico.redefinir_senha(req.token, req.senha)
    return {"ok": True}
