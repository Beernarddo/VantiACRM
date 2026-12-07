"""Anexos da ficha do cliente e da oportunidade (/api/anexos)."""
from urllib.parse import quote

from fastapi import File, Form, Query, UploadFile
from starlette.responses import Response

from vantia.modulos.anexo import servico
from vantia.nucleo.erros import invalido
from vantia.nucleo.rotas import Rotas

r = Rotas("/api/anexos")

# Acima disto a requisição nem é examinada (o limite de upload do sistema anterior).
_MAX_REQUISICAO = 6 * 1024 * 1024


@r.get("")
def listar(organizacao_id: int | None = Query(None, alias="organizacaoId"), oportunidade_id: int | None = Query(None, alias="oportunidadeId")):
    return servico.listar(organizacao_id, oportunidade_id)


@r.post("", status=201)
def anexar(organizacao_id: int | None = Query(None, alias="organizacaoId"), oportunidade_id: int | None = Query(None, alias="oportunidadeId"),
           organizacao_no_form: int | None = Form(None, alias="organizacaoId"), oportunidade_no_form: int | None = Form(None, alias="oportunidadeId"),
           arquivo: UploadFile | None = File(None)):
    """O alvo (organizacaoId ou oportunidadeId) vem na URL ou como campo do formulário."""
    if arquivo is not None and arquivo.size is not None and arquivo.size > _MAX_REQUISICAO:
        raise invalido("Arquivo maior que 5 MB. Divida em partes.")
    conteudo = None if arquivo is None else arquivo.file.read(servico.MAX_ARQUIVO + 1)
    return servico.anexar(organizacao_id if organizacao_id is not None else organizacao_no_form,
                          oportunidade_id if oportunidade_id is not None else oportunidade_no_form,
                          None if arquivo is None else arquivo.filename, None if arquivo is None else arquivo.content_type, conteudo)


@r.get("/{id}/arquivo")
def baixar(id: int):
    """Sempre como download (nunca abre inline no domínio do CRM)."""
    nome, _tipo, conteudo = servico.baixar(id)
    ascii_ = nome.encode("ascii", "replace").decode().replace('"', "_").replace("\\", "_")
    return Response(conteudo, media_type="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename=\"{ascii_}\"; filename*=UTF-8''{quote(nome, safe='')}",
                             "X-Content-Type-Options": "nosniff"})


@r.delete("/{id}", status=204)
def apagar(id: int):
    servico.apagar(id)
