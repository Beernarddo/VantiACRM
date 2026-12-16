"""BI (/api/bi): catálogo, consulta, Excel e análises salvas. Aberto a todos os papéis; o escopo de
cada um é aplicado na consulta (ver servico.py)."""
from fastapi import Query
from starlette.responses import Response

from vantia.modulos.bi import servico
from vantia.modulos.bi.servico import AnaliseReq, CompartilharReq, ConsultaReq
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/bi")


@r.get("/fontes")
def fontes():
    return servico.catalogo()


@r.post("/consultar")
def consultar(req: ConsultaReq):
    return servico.consultar(req)


@r.get("/valores")
def valores(fonte: str | None = Query(None), campo: str | None = Query(None)):
    return servico.valores(fonte, campo)


@r.post("/excel")
def excel(req: ConsultaReq):
    nome, conteudo = servico.excel(req)
    return Response(conteudo, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@r.get("/analises")
def analises():
    return servico.analises()


@r.get("/analises/{id}")
def analise(id: int):
    return servico.analise(id)


@r.post("/analises", status=201)
def criar(req: AnaliseReq):
    return servico.criar(req)


@r.put("/analises/{id}")
def editar(id: int, req: AnaliseReq):
    return servico.editar(id, req)


@r.delete("/analises/{id}")
def excluir(id: int):
    servico.excluir(id)


@r.post("/analises/{id}/compartilhar")
def compartilhar(id: int, req: CompartilharReq):
    return servico.compartilhar(id, req)
