"""Oportunidades: quadro, tabela do CRM, prioridades do dia, detalhe e o ciclo de vida (etapa, ganhar, perder...)."""
import datetime as dt

from fastapi import Query

from vantia.modelos import OportunidadeCategoria
from vantia.modulos.oportunidade import prioridade, servico
from vantia.modulos.oportunidade.servico import Filtro, OportunidadeReq
from vantia.nucleo.comum import Req
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/oportunidades")


class EtapaReq(Req):
    etapa_id: int | None = None


class PerderReq(Req):
    motivo: str | None = None
    detalhe: str | None = None


# As rotas de caminho fixo vêm antes de "/{id}" (senão "quadro" seria lido como id).


@r.get("/quadro")
def quadro(responsavel_id: int | None = Query(None, alias="responsavelId")):
    return servico.quadro(responsavel_id)


@r.get("")
def pesquisar(status: str | None = None, q: str | None = None,
              responsavel_id: int | None = Query(None, alias="responsavelId"),
              etapa_id: int | None = Query(None, alias="etapaId"), produto: str | None = None,
              de: dt.date | None = None, ate: dt.date | None = None, pagina: int | None = None):
    """status: ABERTA, GANHA, PERDIDA ou TODAS (padrão). de/ate = data de inclusão."""
    return servico.pesquisar(Filtro(status, q, responsavel_id, etapa_id, produto, de, ate), pagina)


@r.get("/resumo")
def resumo(q: str | None = None, responsavel_id: int | None = Query(None, alias="responsavelId"),
           etapa_id: int | None = Query(None, alias="etapaId"), produto: str | None = None,
           de: dt.date | None = None, ate: dt.date | None = None):
    return servico.resumo(Filtro(None, q, responsavel_id, etapa_id, produto, de, ate))


@r.get("/prioridades")
def prioridades(responsavel_id: int | None = Query(None, alias="responsavelId")):
    """ "Comece por estas": as abertas que mais pedem atenção hoje, com o motivo."""
    return prioridade.do_dia(responsavel_id)


@r.get("/produtos")
def produtos():
    return servico.produtos()


@r.get("/{id}")
def detalhe(id: int):
    return servico.detalhe(id)


@r.post("", status=201)
def criar(req: OportunidadeReq):
    servico.validar(req)
    return servico.criar(req)


@r.put("/{id}")
def atualizar(id: int, req: OportunidadeReq):
    servico.validar(req)
    return servico.atualizar(id, req)


@r.post("/{id}/etapa")
def mover(id: int, req: EtapaReq):
    return servico.mover(id, req.etapa_id)


@r.put("/{id}/categoria")
def categoria(id: int, corpo: dict):
    """Categoria da previsão: PIPELINE, MELHOR_CASO, COMPROMISSO ou OMITIDA."""
    try:
        c = OportunidadeCategoria[str(corpo.get("categoria"))]
    except KeyError:
        raise invalido("Categoria inválida.") from None
    return servico.categoria(id, c)


@r.post("/{id}/ganhar")
def ganhar(id: int):
    return servico.ganhar(id)


@r.post("/{id}/perder")
def perder(id: int, req: PerderReq):
    return servico.perder(id, req.motivo, req.detalhe)


@r.post("/{id}/reabrir")
def reabrir(id: int):
    return servico.reabrir(id)


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)
