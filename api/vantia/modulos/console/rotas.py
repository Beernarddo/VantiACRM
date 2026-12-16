"""Console Vantia (equipe da Vantia). Tudo aqui exige o login de operador, menos /publico (o login).

As rotas de operador rodam como SISTEMA (enxergam todas as empresas); as de /publico não têm transação
e o serviço abre a própria.
"""
from decimal import Decimal
from fastapi import Query


from vantia.modelos import Segmento
from vantia.modulos.console import auditoria, contas, operadores
from vantia.modulos.plano import servico as planos
from vantia.modulos.plano.servico import Modulo, PlanoReq
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

publico = Rotas("/api/console/publico", acesso="console_publico", etiqueta="console")
r = Rotas("/api/console", acesso="console")


class EntrarReq(Req):
    email: str | None = None
    senha: str | None = None


class CodigoReq(Req):
    desafio: str | None = None
    codigo: str | None = None


class SenhaReq(Req):
    atual: str | None = None
    nova: str | None = None


class OperadorReq(Req):
    nome: str | None = None
    email: str | None = None


class AtivoReq(Req):
    ativo: bool = False


class PrecoReq(Req):
    preco_mensal: Decimal | None = None


def ao_subir() -> None:
    """Na subida da API: quem está em VANTIA_PLATAFORMA_ADMINS vira operador do Console (se ainda não for)."""
    operadores.criar_iniciais()


# ---------------------------------------------------------------- login (público)


@publico.post("/entrar")
def entrar(req: EntrarReq):
    return operadores.entrar(req.email, req.senha)


@publico.post("/codigo")
def codigo(req: CodigoReq):
    return operadores.confirmar_codigo(req.desafio, req.codigo, False)


@publico.post("/configurar-2fa")
def configurar(req: CodigoReq):
    """Primeiro acesso: confirma o app autenticador e já entra."""
    return operadores.confirmar_codigo(req.desafio, req.codigo, True)


# ---------------------------------------------------------------- eu


@r.get("/eu")
def eu():
    return operadores.eu()


@r.put("/eu/senha")
def senha(req: SenhaReq):
    # Trocar a senha encerra as outras sessões; esta continua com o token devolvido.
    return {"token": operadores.trocar_senha(req.atual, req.nova)}


# ---------------------------------------------------------------- contas


@r.get("/painel")
def painel():
    return contas.painel()


@r.get("/contas")
def listar_contas(q: str | None = None, situacao: str | None = None):
    return contas.resumo(q, situacao)


@r.get("/contas/{id}/historico")
def historico(id: int):
    return contas.historico(id)


@r.put("/contas/{id}/teste")
def teste(id: int, req: contas.Teste):
    contas.estender_teste(id, req)


@r.post("/contas/{id}/converter")
def converter(id: int, req: contas.Converter | None = None):
    contas.converter(id, req)


@r.get("/contas/{id}")
def conta(id: int):
    return contas.conta(id)


@r.post("/contas", status=201)
def criar(req: contas.NovaConta):
    return contas.criar(req)


@r.put("/contas/{id}")
def editar(id: int, req: contas.EditarConta):
    contas.editar(id, req)


@r.put("/contas/{id}/suspensao")
def suspender(id: int, req: contas.Suspender):
    contas.suspender(id, req)


@r.post("/contas/{id}/suporte")
def suporte(id: int):
    return contas.entrar_como(id)


# ---------------------------------------------------------------- planos e módulos


@r.get("/modulos")
def modulos():
    precos = planos.precos_modulos()
    return [{"chave": m.chave, "nome": m.nome, "descricao": m.descricao, "precoMensal": precos.get(m.chave)} for m in Modulo]


@r.put("/modulos/{chave}/preco")
def preco_modulo(chave: str, req: PrecoReq):
    """Preço do módulo vendido como extra (vazio = sem preço)."""
    planos.definir_preco_modulo(chave, req.preco_mensal)
    auditoria.anotar("MODULO_PRECO", chave, "sem preço" if req.preco_mensal is None else f"R$ {planos.preco(req.preco_mensal)}")


@r.get("/segmentos")
def segmentos():
    return [s.info() for s in Segmento]


@r.get("/planos")
def listar_planos():
    return planos.planos()


@r.post("/planos", status=201)
def criar_plano(req: PlanoReq):
    id_ = planos.criar(req)
    auditoria.anotar("PLANO_CRIADO", f"Plano {id_}: {req.nome}", _resumo_do_plano(req))
    return {"id": id_}


@r.put("/planos/{id}")
def editar_plano(id: int, req: PlanoReq):
    planos.atualizar(id, req)
    auditoria.anotar("PLANO_ALTERADO", f"Plano {id}: {req.nome}", _resumo_do_plano(req))


# ---------------------------------------------------------------- equipe Vantia


@r.get("/operadores")
def equipe():
    return operadores.listar()


@r.post("/operadores", status=201)
def novo(req: OperadorReq):
    return operadores.criar(req.nome, req.email)


@r.put("/operadores/{id}/ativo")
def ativo(id: int, req: AtivoReq):
    operadores.ativar(id, req.ativo)


@r.post("/operadores/{id}/zerar-2fa")
def zerar(id: int):
    operadores.zerar_2fa(id)


@r.post("/operadores/{id}/redefinir-senha")
def redefinir_senha(id: int):
    """Senha provisória nova para outro operador (aparece só agora); as sessões dele caem."""
    return {"senhaProvisoria": operadores.redefinir_senha(id)}


# ---------------------------------------------------------------- auditoria do Console


@r.get("/auditoria")
def listar_auditoria(acao: str | None = None, operador_id: int | None = Query(None, alias="operadorId"), pagina: int | None = None):
    """O que cada operador fez no Console (equipe, senhas, 2FA, planos, preços, contas, suporte)."""
    return auditoria.listar(acao, operador_id, pagina)


@r.get("/auditoria/acoes")
def acoes_da_auditoria():
    return auditoria.ACOES


def _resumo_do_plano(req: PlanoReq) -> str:
    preco = "sem preço" if req.preco_mensal is None else f"R$ {planos.preco(req.preco_mensal)}"
    return (f"{preco}; módulos: {', '.join(req.modulos or []) or 'nenhum'}; "
            f"usuários: {req.max_usuarios or 'sem limite'}; {'inativo' if req.ativo is False else 'ativo'}")
