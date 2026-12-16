"""Conexões com o sistema do cliente (tela de Integrações, só administrador): o Vantia busca os dados lá."""
from vantia.modulos.conexao import servico
from vantia.nucleo.comum import Req
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/conexoes", papeis=("ADMIN",), etiqueta="conexoes")


class ConexaoReq(Req):
    nome: str | None = None
    url_base: str | None = None
    autenticacao: str | None = None  # NENHUMA, CABECALHO ou LOGIN
    cabecalho: str | None = None
    segredo: str | None = None  # a chave, ou o JSON do login; vazio na edição = manter o guardado
    login_caminho: str | None = None
    login_campo: str | None = None
    ativo: bool | None = None


class BuscaReq(Req):
    destino: str | None = None  # uma das chaves de servico.DESTINOS (LEADS, OPORTUNIDADES, CONTATOS, CONTRATOS...)
    caminho: str | None = None
    lista_em: str | None = None
    mapa: dict[str, str | None] | None = None
    automatica: bool | None = None
    criar_etapas: bool | None = None  # só OPORTUNIDADES: cria no funil a etapa que não existir


class TesteReq(Req):
    caminho: str | None = None
    lista_em: str | None = None


@r.get("")
def listar():
    return servico.listar()


@r.get("/campos")
def campos():
    """Campos do Vantia que cada destino aceita (para montar o mapa)."""
    return servico.campos_dos_destinos()


@r.post("", status=201, sem_suporte="criar conexões com outros sistemas")
def criar(req: ConexaoReq):
    return servico.criar(req.model_dump())


@r.put("/{id}", sem_suporte="mudar o endereço ou a credencial de conexões")
def atualizar(id: int, req: ConexaoReq):
    return servico.atualizar(id, req.model_dump())


@r.delete("/{id}", status=204)
def excluir(id: int):
    servico.excluir(id)


@r.post("/{id}/testar")
def testar(id: int, req: TesteReq | None = None):
    return servico.testar(id, None if req is None else req.caminho, None if req is None else req.lista_em)


@r.post("/{id}/buscas", status=201)
def criar_busca(id: int, req: BuscaReq):
    return servico.criar_busca(id, req.model_dump())


@r.put("/buscas/{id}")
def atualizar_busca(id: int, req: BuscaReq):
    return servico.atualizar_busca(id, req.model_dump())


@r.delete("/buscas/{id}", status=204)
def excluir_busca(id: int):
    servico.excluir_busca(id)


@r.post("/buscas/{id}/rodar")
def rodar(id: int):
    return servico.rodar(id)
