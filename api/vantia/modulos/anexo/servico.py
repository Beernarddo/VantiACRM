"""Anexos da ficha (o arquivo fica no banco). Cliente: quem vê o cliente vê os anexos. Oportunidade:
segue a carteira (vendedor só as dele). Apagar: quem enviou ou a gestão. Até 5 MB por arquivo e
500 MB por empresa.
"""
from __future__ import annotations

import re

from sqlalchemy import delete, func, select, update

from vantia.modelos import Anexo, Organizacao, Usuario
from vantia.modulos.comum import referencias
from vantia.nucleo.acesso import VENDEDOR, eu
from vantia.nucleo.comum import buscar as buscar_registro
from vantia.nucleo.comum import texto
from vantia.nucleo.db import db
from vantia.nucleo.erros import NegocioException, invalido

MAX_ARQUIVO = 5 * 1024 * 1024
MAX_EMPRESA = 500 * 1024 * 1024
BLOQUEADOS = frozenset({"exe", "bat", "cmd", "com", "msi", "js", "vbs", "ps1", "scr", "jar", "sh", "html", "htm", "svg"})
_PROIBIDOS_NO_NOME = re.compile(r'[\x00-\x1f\x7f"<>|:*?]')


def _oportunidade(id_: int):
    """A oportunidade, se quem está logado pode vê-la (404 se não)."""
    from vantia.modulos.oportunidade.servico import buscar

    return buscar(id_)


def _registrar_na_oportunidade(op, texto_: str) -> None:
    from vantia.modulos.oportunidade.servico import registrar

    registrar(op, texto_)


def _dto(linha) -> dict:
    return {"id": linha.id, "nome": linha.nome, "tipo": linha.tipo, "tamanho": linha.tamanho, "usuarioId": linha.usuario_id,
            "usuarioNome": linha.usuario_nome, "criadoEm": linha.criado_em}


def _lista(condicao) -> list[dict]:
    """Lista sem carregar o conteúdo dos arquivos."""
    return [_dto(x) for x in db().execute(
        select(Anexo.id, Anexo.nome, Anexo.tipo, Anexo.tamanho, Anexo.usuario_id, Usuario.nome.label("usuario_nome"), Anexo.criado_em)
        .join(Usuario, Usuario.id == Anexo.usuario_id).where(condicao).order_by(Anexo.criado_em.desc()))]


def listar(organizacao_id: int | None, oportunidade_id: int | None) -> list[dict]:
    if oportunidade_id is not None:
        _oportunidade(oportunidade_id)
        return _lista(Anexo.oportunidade_id == oportunidade_id)
    if organizacao_id is not None:
        _organizacao(organizacao_id)
        return _lista(Anexo.organizacao_id == organizacao_id)
    raise invalido("Informe o cliente ou a oportunidade.")


def anexar(organizacao_id: int | None, oportunidade_id: int | None, nome_original: str | None, tipo_informado: str | None,
           conteudo: bytes | None) -> dict:
    if (organizacao_id is None) == (oportunidade_id is None):
        raise invalido("Anexe ao cliente ou à oportunidade.")
    if not conteudo:
        raise invalido("Escolha um arquivo.")
    if len(conteudo) > MAX_ARQUIVO:
        raise NegocioException(413, "Arquivo maior que 5 MB.")
    nome = nome_seguro(nome_original)
    ext = nome.rsplit(".", 1)[1].lower() if "." in nome else ""
    if ext in BLOQUEADOS:
        raise invalido("Tipo de arquivo não permitido.")
    if espaco_usado() + len(conteudo) > MAX_EMPRESA:
        raise NegocioException(409, "Espaço de anexos da empresa esgotado (500 MB). Apague arquivos antigos.")
    org = None if organizacao_id is None else _organizacao(organizacao_id)
    op = None if oportunidade_id is None else _oportunidade(oportunidade_id)
    tipo = texto(tipo_informado)
    eu_ = referencias.eu_usuario()
    a = Anexo(organizacao=org, oportunidade=op, nome=nome, tipo="application/octet-stream" if tipo is None else _truncar(tipo, 120),
              conteudo=conteudo, usuario=eu_)
    db().add(a)
    db().flush()
    if op is not None:
        _registrar_na_oportunidade(op, f'Anexou o arquivo "{nome}".')
    return {"id": a.id, "nome": a.nome, "tipo": a.tipo, "tamanho": a.tamanho, "usuarioId": eu_.id, "usuarioNome": eu_.nome,
            "criadoEm": a.criado_em}


def baixar(id_: int) -> tuple[str, str, bytes]:
    """(nome, tipo, conteúdo) do anexo."""
    a = _acessivel(id_)
    return a.nome, a.tipo, a.conteudo


def apagar(id_: int) -> None:
    a = _acessivel(id_)
    if eu().papel == VENDEDOR and a.usuario_id != eu().id:
        raise NegocioException(403, "Só quem enviou ou a gestão pode apagar o anexo.")
    if a.oportunidade is not None:
        _registrar_na_oportunidade(a.oportunidade, f'Apagou o anexo "{a.nome}".')
    db().delete(a)


# ---------- usados por outros módulos (excluir oportunidade/cliente, mesclar cadastros) ----------


def espaco_usado() -> int:
    return db().execute(select(func.coalesce(func.sum(Anexo.tamanho), 0))).scalar_one()


def apagar_da_oportunidade(oportunidade_id: int) -> None:
    db().execute(delete(Anexo).where(Anexo.oportunidade_id == oportunidade_id))


def apagar_da_organizacao(organizacao_id: int) -> None:
    db().execute(delete(Anexo).where(Anexo.organizacao_id == organizacao_id))


def mover_organizacao(origem: int, destino: int) -> int:
    """Passa os anexos de um cliente para outro (mesclar duplicados). Devolve quantos."""
    return db().execute(update(Anexo).where(Anexo.organizacao_id == origem).values(organizacao_id=destino)).rowcount


# ---------- apoio ----------


def _acessivel(id_: int) -> Anexo:
    a = buscar_registro(Anexo, id_, "Anexo")
    if a.oportunidade_id is not None:
        _oportunidade(a.oportunidade_id)
    return a


def _organizacao(id_: int) -> Organizacao:
    o = buscar_registro(Organizacao, id_)
    if o is None:
        raise NegocioException(404, "Cliente não encontrado.")
    return o


def nome_seguro(original: str | None) -> str:
    """Só o nome do arquivo (sem pasta), sem caracteres de controle nem os que o Windows recusa."""
    n = "" if original is None else original.replace("\\", "/")
    n = _PROIBIDOS_NO_NOME.sub("_", n[n.rfind("/") + 1:]).strip(" ")
    if n in ("", ".", ".."):
        n = "arquivo"
    return _truncar(n, 200)


def _truncar(s: str, maximo: int) -> str:
    # Corta pelo começo: o fim do nome (a extensão) é o que importa.
    return s[-maximo:] if len(s) > maximo else s
