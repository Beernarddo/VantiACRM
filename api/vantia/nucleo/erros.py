"""Toda resposta de erro da API tem o formato {"erro": "mensagem"}."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DataError, IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

log = logging.getLogger("vantia.erros")


class NegocioException(Exception):
    """Erro esperado, com mensagem pronta para mostrar na tela."""

    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status = status
        self.mensagem = mensagem

    @staticmethod
    def nao_encontrado(oque: str) -> "NegocioException":
        return NegocioException(404, f"{oque} não encontrado.")


class AcessoNegado(Exception):
    """Papel sem permissão (403 "Você não tem permissão para isso.")."""


def invalido(msg: str) -> NegocioException:
    return NegocioException(400, msg)


def conflito(msg: str) -> NegocioException:
    return NegocioException(409, msg)


def resposta_erro(status: int, msg: str) -> JSONResponse:
    return JSONResponse({"erro": msg}, status_code=status)


def registrar(app: FastAPI) -> None:
    @app.exception_handler(NegocioException)
    async def _negocio(req: Request, e: NegocioException):
        return resposta_erro(e.status, e.mensagem)

    @app.exception_handler(AcessoNegado)
    async def _negado(req: Request, e: AcessoNegado):
        return resposta_erro(403, "Você não tem permissão para isso.")

    @app.exception_handler(RequestValidationError)
    async def _validacao(req: Request, e: RequestValidationError):
        return resposta_erro(400, "Dados inválidos.")

    @app.exception_handler(IntegrityError)
    async def _integridade(req: Request, e: IntegrityError):
        return resposta_erro(409, "Já existe um registro com esses dados.")

    @app.exception_handler(DataError)
    async def _dado_recusado(req: Request, e: DataError):
        # O banco recusou o valor (texto com NUL, número que não cabe na coluna): entrada inválida, não erro nosso.
        return resposta_erro(400, "Dados inválidos.")

    @app.exception_handler(StarletteHTTPException)
    async def _http(req: Request, e: StarletteHTTPException):
        if e.status_code == 404:
            return resposta_erro(404, "Não encontrado.")
        if e.status_code == 413:
            return resposta_erro(400, "Arquivo maior que 5 MB. Divida em partes.")
        return resposta_erro(e.status_code, str(e.detail) if e.status_code < 500 else "Erro inesperado. Tente de novo.")

    @app.exception_handler(Exception)
    async def _inesperado(req: Request, e: Exception):
        log.exception("Erro inesperado em %s %s", req.method, req.url.path)
        return resposta_erro(500, "Erro inesperado. Tente de novo.")
