"""A empresa logada: dados, limites de desconto e personalização (esta, só pela sessão de suporte)."""
import re
from decimal import Decimal

from vantia.modelos import CampoPersonalizacao, Personalizacao, Segmento
from vantia.modulos.empresa import servico
from vantia.nucleo.comum import Req, max_tam
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/empresa")
_SUPORTE = {"papeis": ("SUPORTE",), "suporte": True}
_DOCUMENTO = re.compile(r"[\d./\-\s]{0,20}")


class EmpresaReq(Req):
    nome: str | None = None
    documento: str | None = None
    marca: str | None = None  # nome no topo do sistema; "" ou null volta ao padrão


class DescontosReq(Req):
    vendedor: Decimal | None = None
    gestor: Decimal | None = None


class CampoReq(Req):
    visivel: bool | None = None
    rotulo: str | None = None


class PersonalizacaoReq(Req):
    modulos_desligados: list[str | None] | None = None
    campos: dict[str, CampoReq | None] | None = None
    tipos: list[str | None] | None = None


class AplicarReq(Req):
    """Aplicar modelo: trocarFunil também substitui etapas e motivos de perda (só sem oportunidades)."""

    segmento: str | None = None
    trocar_funil: bool | None = None


@r.get("")
def minha():
    return servico.minha()


@r.get("/descontos")
def descontos():
    return servico.descontos()


@r.put("/descontos", papeis=("ADMIN",))
def salvar_descontos(req: DescontosReq):
    return servico.salvar_descontos(req.vendedor, req.gestor)


@r.get("/personalizacao")
def personalizacao():
    return servico.personalizacao()


@r.put("/personalizacao", **_SUPORTE)
def salvar_personalizacao(req: PersonalizacaoReq | None = None):
    """Personalização e modelo do negócio: só a Vantia (sessão de suporte, pelo Console)."""
    if req is None:
        return servico.salvar_personalizacao(None)
    campos = {k: CampoPersonalizacao(bool(c.visivel), c.rotulo) for k, c in (req.campos or {}).items() if c is not None}
    return servico.salvar_personalizacao(Personalizacao(tuple(req.modulos_desligados or ()), campos, tuple(req.tipos or ())))


@r.get("/personalizacao/opcoes")
def opcoes():
    """Opções da tela de personalização: módulos e campos que podem mudar."""
    return {"modulos": Personalizacao.MODULOS, "campos": Personalizacao.CAMPOS, "segmentos": [s.info() for s in Segmento]}


@r.post("/segmento", **_SUPORTE)
def aplicar_segmento(req: AplicarReq):
    return servico.aplicar_segmento(req.segmento, bool(req.trocar_funil))


@r.put("", papeis=("ADMIN",))
def atualizar(req: EmpresaReq):
    max_tam(req.nome, 160, "Nome muito longo.")
    if req.documento is not None and not _DOCUMENTO.fullmatch(req.documento):
        raise invalido("CNPJ inválido.")
    max_tam(req.marca, 40, "Nome da marca muito longo (até 40 letras).")
    return servico.atualizar(req.nome, req.documento, req.marca, req.informado("marca"))
