"""Clientes (empresas para quem a equipe vende). O endereço da API continua /api/organizacoes."""
from fastapi import Query

from vantia.modulos.organizacao import servico
from vantia.modulos.organizacao.servico import Filtro, OrganizacaoReq, PosVendaReq
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/organizacoes")


class MesclarReq(Req):
    duplicado_id: int | None = None


class MatrizReq(Req):
    matriz_id: int | None = None


@r.get("")
def pesquisar(q: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
              situacao: str | None = None, farol: str | None = None,
              sem_contato30: bool = Query(False, alias="semContato30"),
              fora_da_periodicidade: bool = Query(False, alias="foraDaPeriodicidade"),
              sem_responsavel: bool = Query(False, alias="semResponsavel"),
              nunca_contatado: bool = Query(False, alias="nuncaContatado"), pagina: int | None = None):
    """farol: Verde, Amarelo, Vermelho ou SEM. situacao: PROSPECT, CLIENTE, INATIVO."""
    return servico.pesquisar(Filtro(q, responsavel_id, situacao, farol, sem_contato30, fora_da_periodicidade,
                                    sem_responsavel, nunca_contatado), pagina)


@r.get("/resumo")
def resumo(q: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
           situacao: str | None = None):
    return servico.resumo(Filtro(q, responsavel_id, situacao))


@r.get("/{id}")
def detalhe(id: int):
    return servico.detalhe(id)


@r.post("", status=201)
def criar(req: OrganizacaoReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: OrganizacaoReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.put("/{id}/pos-venda")
def pos_venda(id: int, req: PosVendaReq):
    servico.validar_pos_venda(req)
    return servico.atualizar_pos_venda(id, req)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)


@r.post("/{id}/mesclar")
def mesclar(id: int, req: MesclarReq):
    """Junta o cadastro duplicado neste (gestão)."""
    return servico.mesclar(id, req.duplicado_id)


@r.put("/{id}/matriz")
def matriz(id: int, req: MatrizReq):
    """Define a matriz (empresa-mãe): {"matrizId": 12} ou {"matrizId": null} para tirar."""
    return servico.definir_matriz(id, req.matriz_id)
