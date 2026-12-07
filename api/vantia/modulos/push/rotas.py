"""Avisos no aparelho (Meu perfil)."""
from vantia.modulos.push import servico
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/push")


class InscricaoReq(Req):
    endpoint: str | None = None
    keys: dict[str, str | None] | None = None
    aparelho: str | None = None


class EndpointReq(Req):
    endpoint: str | None = None


@r.get("")
def estado():
    """Chave pública VAPID (o navegador precisa dela para inscrever o aparelho) e quantos aparelhos a pessoa tem."""
    return {"chave": servico.chave_publica(), "aparelhos": servico.aparelhos()}


@r.post("/inscricoes")
def inscrever(req: InscricaoReq):
    servico.inscrever(req)


@r.post("/inscricoes/remover")
def remover(req: EndpointReq):
    servico.remover(req.endpoint)


@r.post("/teste")
def teste():
    return {"aparelhos": servico.teste()}
