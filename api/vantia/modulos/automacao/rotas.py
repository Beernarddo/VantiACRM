"""Automações: qualquer usuário lista; administrador e gestor criam, alteram, excluem e rodam."""
from vantia.modulos.automacao import servico
from vantia.modulos.automacao.servico import AutomacaoReq
from vantia.nucleo.comum import exigir, max_tam
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/automacoes")


def _validar(req: AutomacaoReq) -> None:
    exigir(req.tipo, "Escolha o tipo.")
    if req.dias is not None and not 1 <= req.dias <= 365:
        raise invalido("Dias de 1 a 365.")
    if req.prazo_dias is not None and not 0 <= req.prazo_dias <= 90:
        raise invalido("Prazo de 0 a 90 dias.")
    max_tam(req.titulo, 160, "Título muito longo.")
    max_tam(req.campo, 40, "Campo muito longo.")


@r.get("")
def listar():
    return servico.listar()


@r.post("", status=201)
def criar(req: AutomacaoReq):
    _validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: AutomacaoReq):
    _validar(req)
    return servico.atualizar(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)


@r.post("/rodar")
def rodar():
    """Roda agora as regras por tempo (parado, periodicidade) da sua empresa."""
    return {"criadas": servico.rodar_agora()}
