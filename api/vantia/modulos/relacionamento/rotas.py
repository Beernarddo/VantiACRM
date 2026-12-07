"""Busca da prospecção, listas do CRM e o histórico de relacionamento com o cliente."""
from vantia.modulos.relacionamento import busca, opcoes, servico
from vantia.modulos.relacionamento.servico import RelacionamentoReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api", etiqueta="relacionamento")


@r.get("/crm/busca")
def buscar(q: str | None = None):
    """Prospecção > Buscar: clientes, leads e contatos por nome, CNPJ, e-mail ou telefone."""
    return busca.buscar(q)


@r.get("/crm/opcoes")
def listas():
    """Tipos de contato, motivos, faróis e periodicidades (as listas do Nexo)."""
    return opcoes.todas()


@r.post("/organizacoes/{id}/relacionamentos", status=201)
def registrar(id: int, req: RelacionamentoReq):
    servico.validar(req)
    return {"id": servico.registrar(id, req)}


@r.put("/relacionamentos/{id}")
def editar(id: int, req: RelacionamentoReq):
    servico.validar(req)
    servico.editar(id, req)
    return {"ok": True}


@r.delete("/relacionamentos/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)
