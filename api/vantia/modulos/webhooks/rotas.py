"""Webhooks (tela de Integrações, só administrador) e consulta de eventos para integrações."""
from vantia.modulos.webhooks import servico
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/webhooks", papeis=("ADMIN",), etiqueta="webhooks")
integracao = Rotas("/api/integracao/v1", acesso="integracao", etiqueta="integracao")


class WebhookReq(Req):
    nome: str | None = None
    url: str | None = None
    eventos: list[str] | None = None
    ativo: bool | None = None


@r.get("")
def listar():
    return servico.listar()


@r.get("/catalogo")
def catalogo():
    """Lista dos eventos que existem, com a descrição de cada um."""
    return servico.catalogo()


@r.post("", status=201, sem_suporte="criar webhooks")
def criar(req: WebhookReq):
    return servico.criar(req.nome, req.url, req.eventos)


@r.put("/{id}", sem_suporte="mudar o endereço de webhooks")
def atualizar(id: int, req: WebhookReq):
    return servico.atualizar(id, req.nome, req.url, req.eventos, req.ativo)


@r.delete("/{id}")
def excluir(id: int):
    servico.excluir(id)


@r.post("/{id}/testar")
def testar(id: int):
    return servico.testar(id)


@r.get("/{id}/entregas")
def entregas(id: int):
    return servico.entregas(id)


@integracao.get("/eventos")
def eventos(desde: int | None = None, limite: int | None = None, tipos: str | None = None):
    """Eventos depois do id `desde`, em ordem. `tipos` filtra (separados por vírgula, aceita curinga)."""
    return servico.eventos_desde(desde, limite, tipos)


@integracao.get("/eventos/catalogo")
def catalogo_integracao():
    return servico.catalogo()


@integracao.post("/eventos/teste")
def teste():
    """Publica um evento teste.ping: serve para conferir o WebSocket e os webhooks."""
    return servico.ping_integracao()
