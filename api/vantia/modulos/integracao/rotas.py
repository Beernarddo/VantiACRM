"""Porta de entrada para outros sistemas: chaves de API (/api/chaves), API de integração
(/api/integracao/v1, com chave) e importação de planilha (/api/importacao)."""
from fastapi import File, Query, UploadFile
from starlette.responses import Response

from vantia.modulos.empresa import servico as empresas
from vantia.modulos.integracao import importacao, recebimento, servico
from vantia.modulos.integracao.recebimento import LeadEntrada, OportunidadeEntrada
from vantia.nucleo.acesso import eu
from vantia.nucleo.comum import Req, exigir, max_tam
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

# Chaves de API: o administrador da empresa gerencia (e a sessão de suporte da Vantia).
r_chaves = Rotas("/api/chaves", papeis=("ADMIN",), etiqueta="chaves")
# As rotas de eventos da integração ficam no módulo de webhooks, com este mesmo prefixo.
r_integracao = Rotas("/api/integracao/v1", acesso="integracao", etiqueta="integracao")
r_importacao = Rotas("/api/importacao", etiqueta="importacao")

MAXIMO_POR_CHAMADA = 500


class NovaChaveReq(Req):
    nome: str | None = None


# ---------------------------------------------------------------- /api/chaves


@r_chaves.get("", suporte=True)
def listar():
    return servico.listar()


@r_chaves.post("", status=201, suporte=True)
def criar(req: NovaChaveReq):
    exigir(req.nome, "Dê um nome para a chave.")
    max_tam(req.nome, 80, "Nome muito longo.")
    return servico.criar(req.nome)


@r_chaves.delete("/{id}", status=204, suporte=True)
def revogar(id: int):
    servico.revogar(id)


# ---------------------------------------------------------------- /api/integracao/v1


@r_integracao.get("/ping")
def ping():
    """Para testar a conexão: devolve a empresa dona da chave."""
    return {"ok": True, "empresa": empresas.minha()["nome"], "chave": eu().nome}


@r_integracao.post("/leads")
def leads(itens: list[LeadEntrada | None]):
    """Cria ou atualiza leads pelo `codigoExterno`. Um item com erro não desfaz os outros."""
    _exigir_limite(itens)
    return recebimento.leads(itens, [], 1)


@r_integracao.post("/oportunidades")
def oportunidades(itens: list[OportunidadeEntrada | None], criar_etapas: bool = Query(False, alias="criarEtapas")):
    """Cria ou atualiza oportunidades pelo `codigoExterno`. Um item com erro não desfaz os outros.
    `?criarEtapas=true`: a etapa que não existir no funil é criada no fim dele."""
    _exigir_limite(itens)
    return recebimento.oportunidades(itens, [], 1, criar_etapas=criar_etapas)


def _exigir_limite(itens: list) -> None:
    if len(itens) > MAXIMO_POR_CHAMADA:
        raise invalido(f"Máximo de {MAXIMO_POR_CHAMADA} registros por chamada. Divida em lotes.")


# ---------------------------------------------------------------- /api/importacao


@r_importacao.post("/leads")
def importar_leads(arquivo: UploadFile | None = File(None)):
    p = importacao.ler(arquivo, importacao.COLUNAS_LEAD)
    return recebimento.leads([LeadEntrada(**m) for m in p.linhas], p.ignoradas, 2)


@r_importacao.post("/oportunidades")
def importar_oportunidades(arquivo: UploadFile | None = File(None), criar_etapas: bool = Query(False, alias="criarEtapas")):
    p = importacao.ler(arquivo, importacao.COLUNAS_OPORTUNIDADE)
    return recebimento.oportunidades([OportunidadeEntrada(**m) for m in p.linhas], p.ignoradas, 2, criar_etapas=criar_etapas)


@r_importacao.get("/modelo/{tipo}")
def modelo(tipo: str, formato: str = Query("csv")):
    """Planilha modelo. `formato=xlsx`: Excel formatado, com instruções e listas de escolha da empresa.
    Sem o parâmetro: CSV simples (ponto e vírgula + BOM UTF-8), como sempre foi."""
    if formato.lower() == "xlsx":
        nome, conteudo = importacao.modelo_excel(tipo)
        return Response(conteudo, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{nome}"'})
    nome, csv = importacao.modelo(tipo)
    return Response(("﻿" + csv).encode("utf-8"), media_type="text/csv;charset=UTF-8",
                    headers={"Content-Disposition": f'attachment; filename="{nome}"'})
