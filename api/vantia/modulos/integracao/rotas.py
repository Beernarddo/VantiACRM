"""Porta de entrada para outros sistemas: chaves de API (/api/chaves), API de integração
(/api/integracao/v1, com chave) e importação de planilha (/api/importacao)."""
import threading
from contextlib import contextmanager

from fastapi import File, Query, UploadFile
from starlette.responses import Response

from vantia.modulos.empresa import servico as empresas
from vantia.modulos.integracao import importacao, recebimento, servico
from vantia.modulos.integracao.recebimento import LeadEntrada, OportunidadeEntrada
from vantia.nucleo.acesso import VENDEDOR, eu
from vantia.nucleo.comum import Req, exigir, max_tam
from vantia.nucleo.erros import NegocioException, invalido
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


@r_chaves.post("", status=201, suporte=True, sem_suporte="criar chaves de API")
def criar(req: NovaChaveReq):
    exigir(req.nome, "Dê um nome para a chave.")
    max_tam(req.nome, 80, "Nome muito longo.")
    return servico.criar(req.nome)


@r_chaves.delete("/{id}", status=204, suporte=True, sem_suporte="revogar chaves de API")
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


# Importar é pesado (lê o arquivo inteiro e grava linha a linha, prendendo uma thread da API): uma importação por
# empresa de cada vez e poucas ao mesmo tempo no servidor todo. O resto recebe 429 na hora, sem ocupar thread.
# (Na memória do processo: é um freio contra abuso, não uma fila.)
MAX_IMPORTACOES_SIMULTANEAS = 3
# Vendedor importa a própria lista (fica tudo com ele), mas em lotes menores que os da gestão.
MAXIMO_DO_VENDEDOR = 500
_importando: set[int] = set()
_trava_importacao = threading.Lock()


@contextmanager
def _vez_de_importar():
    empresa = eu().empresa_id
    with _trava_importacao:
        if empresa in _importando:
            raise NegocioException(429, "Já existe uma importação da sua empresa em andamento. Espere terminar e envie de novo.")
        if len(_importando) >= MAX_IMPORTACOES_SIMULTANEAS:
            raise NegocioException(429, "Muitas importações ao mesmo tempo. Tente de novo em um minuto.")
        _importando.add(empresa)
    try:
        yield
    finally:
        with _trava_importacao:
            _importando.discard(empresa)


def _ler_planilha(arquivo: UploadFile | None, colunas: dict[str, str]) -> importacao.Planilha:
    p = importacao.ler(arquivo, colunas)
    if eu().papel == VENDEDOR and len(p.linhas) > MAXIMO_DO_VENDEDOR:
        raise invalido(f"Vendedor importa até {MAXIMO_DO_VENDEDOR} linhas por planilha. Divida em partes ou peça a um gestor.")
    return p


@r_importacao.post("/leads")
def importar_leads(arquivo: UploadFile | None = File(None)):
    with _vez_de_importar():
        p = _ler_planilha(arquivo, importacao.COLUNAS_LEAD)
        return recebimento.leads([LeadEntrada(**m) for m in p.linhas], p.ignoradas, 2)


@r_importacao.post("/oportunidades")
def importar_oportunidades(arquivo: UploadFile | None = File(None), criar_etapas: bool = Query(False, alias="criarEtapas")):
    with _vez_de_importar():
        p = _ler_planilha(arquivo, importacao.COLUNAS_OPORTUNIDADE)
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
