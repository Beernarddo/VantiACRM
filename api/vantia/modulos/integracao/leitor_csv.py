"""Lê CSV como o Excel brasileiro salva: separador ; (ou , ou tab, detectado), aspas, quebra de
linha dentro de aspas, e arquivo em UTF-8 ou Windows-1252 (o "CSV" comum do Excel)."""
from __future__ import annotations

from vantia.nucleo.erros import invalido

# Os mesmos tetos da planilha do Excel (planilha_excel.py): a leitura para cedo, com mensagem clara.
MAX_LINHAS = 5000
MAX_COLUNAS = 200


def ler(conteudo: bytes) -> list[list[str]]:
    texto = _decodificar(conteudo)
    if texto.startswith("﻿"):
        texto = texto[1:]
    sep = _detectar_separador(texto)
    linhas: list[list[str]] = []
    atual: list[str] = []
    campo: list[str] = []
    aspas = False
    i, n = 0, len(texto)

    def fechar_linha() -> None:
        nonlocal atual
        atual.append("".join(campo))
        campo.clear()
        if len(atual) > MAX_COLUNAS:
            raise invalido(f"A planilha tem colunas demais (mais de {MAX_COLUNAS}). Confira o separador ou apague as colunas vazias.")
        if any(c.strip() for c in atual):  # linha toda em branco não conta
            linhas.append(atual)
            if len(linhas) > MAX_LINHAS + 1:
                raise invalido(f"A planilha tem mais de {MAX_LINHAS} linhas. Divida em partes.")
        atual = []

    while i < n:
        c = texto[i]
        if aspas:
            if c == '"':
                if i + 1 < n and texto[i + 1] == '"':
                    campo.append('"')
                    i += 1
                else:
                    aspas = False
            else:
                campo.append(c)
        elif c == '"':
            aspas = True
        elif c == sep:
            atual.append("".join(campo))
            campo.clear()
        elif c in "\n\r":
            if c == "\r" and i + 1 < n and texto[i + 1] == "\n":
                i += 1
            fechar_linha()
        else:
            campo.append(c)
        i += 1
    fechar_linha()
    return linhas


def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def _detectar_separador(texto: str) -> str:
    fim = texto.find("\n")
    cabecalho = texto if fim < 0 else texto[:fim]
    pv = v = tab = 0
    aspas = False
    for c in cabecalho:
        if c == '"':
            aspas = not aspas
        elif not aspas and c == ";":
            pv += 1
        elif not aspas and c == ",":
            v += 1
        elif not aspas and c == "\t":
            tab += 1
    if tab > pv and tab > v:
        return "\t"
    return ";" if pv >= v else ","
