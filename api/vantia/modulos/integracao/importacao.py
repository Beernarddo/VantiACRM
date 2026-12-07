"""Importação de planilha CSV (salva do Excel ou exportada de outro CRM). Usa a mesma regra da API
de integração. As colunas são reconhecidas pelo nome (com ou sem acento, vários sinônimos)."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import UploadFile

from vantia.modulos.integracao import leitor_csv, planilha_excel, texto
from vantia.nucleo.erros import invalido

TAMANHO_MAXIMO = 5 * 1024 * 1024


def _mapa(*pares: str) -> dict[str, str]:
    """Coluna da planilha (normalizada) -> campo. O primeiro campo que usa um sinônimo fica com ele."""
    m: dict[str, str] = {}
    for campo, sinonimos in zip(pares[::2], pares[1::2]):
        for s in sinonimos.split(" "):
            m.setdefault(s, campo)
    return m


COLUNAS_LEAD = _mapa(
    "codigoExterno", "codigoexterno codigo cod id idexterno idcrm",
    "razaoSocial", "razaosocial empresa cliente nome nomeempresa nomefantasia",
    "cnpj", "cnpj documento cpfcnpj",
    "contatoNome", "contatonome contato nomecontato pessoa responsavelcliente",
    "telefone", "telefone fone celular whatsapp tel",
    "email", "email",
    "interesse", "interesse produto produtodeinteresse",
    "status", "status situacao",
    "campanha", "campanha",
    "origem", "origem fonte bandeira canal",
    "observacoes", "observacoes observacao obs comentario comentarios",
    "responsavel", "responsavel vendedor assessor emailresponsavel dono")

COLUNAS_OPORTUNIDADE = _mapa(
    "codigoExterno", "codigoexterno codigo cod id idexterno idcrm",
    "titulo", "titulo oportunidade nomeoportunidade",
    "empresa", "empresa razaosocial cliente nomeempresa",
    "cnpj", "cnpj documento cpfcnpj",
    "contato", "contato contatonome nomecontato",
    "telefone", "telefone fone celular whatsapp",
    "email", "email",
    "produto", "produto servico plano",
    "tipo", "tipo tipooportunidade tipodenegocio",
    "etapa", "etapa fase estagio",
    "status", "status situacao resultado",
    "motivoPerda", "motivoperda motivo motivodaperda",
    "mensalidade", "mensalidade mensal valormensal",
    "instalacao", "instalacao taxadeinstalacao valorinstalacao",
    "valor", "valor valortotal total",
    "previsaoFechamento", "previsaofechamento previsao datafechamento previsaodefechamento",
    # "Data fechamento" sozinho continua sendo a previsão (planilhas antigas); a data em que fechou tem títulos próprios.
    "dataFechamento", "fechadaem fechadoem datadofechamento datadefechamento dataganho datadavenda dataencerramento",
    "origem", "origem fonte bandeira canal",
    "responsavel", "responsavel vendedor assessor emailresponsavel dono")

_MODELO_LEADS = (
    "Código externo;Razão social;CNPJ;Contato;Telefone;E-mail;Interesse;Status;Campanha;Origem;Observações;Responsável\n"
    "LD-1001;Padaria Central LTDA;12.345.678/0001-90;Joana Lima;(11) 99999-0000;joana@padaria.com;Link dedicado;Novo;"
    "Black Friday;Site;Pediu contato à tarde;\n")

_MODELO_OPORTUNIDADES = (
    "Código externo;Título;Empresa;CNPJ;Contato;Telefone;E-mail;Produto;Tipo;Etapa;Status;Motivo perda;Mensalidade;"
    "Instalação;Valor total;Previsão fechamento;Origem;Responsável\n"
    "OP-1001;Link 200MB - Padaria Central;Padaria Central LTDA;12.345.678/0001-90;Joana Lima;(11) 99999-0000;"
    "joana@padaria.com;Link dedicado;Nova venda;Proposta;Aberta;;1.200,00;500,00;14.900,00;31/12/2026;Site;\n")


def modelo_excel(tipo: str) -> tuple[str, bytes]:
    """(nome do arquivo, conteúdo) do modelo em Excel, com as listas da empresa de quem pede: etapas do funil,
    tipos de oportunidade e os e-mails dos usuários ativos."""
    from sqlalchemy import select

    from vantia.modelos import Etapa, Usuario
    from vantia.modulos.empresa import servico as empresas
    from vantia.nucleo.db import db

    tipo = "oportunidades" if tipo == "oportunidades" else "leads"
    listas = {
        "etapas": [e.nome for e in db().execute(select(Etapa).order_by(Etapa.ordem, Etapa.id)).scalars()],
        "tipos": list((empresas.minha().get("personalizacao") or {}).get("tipos") or []),
        "responsaveis": [u.email for u in db().execute(select(Usuario).where(Usuario.ativo.is_(True)).order_by(Usuario.nome)).scalars()],
    }
    return f"modelo-{tipo}.xlsx", planilha_excel.gerar_modelo(tipo, listas)


def modelo(tipo: str) -> tuple[str, str]:
    """(nome do arquivo, conteúdo) da planilha modelo. Qualquer tipo que não seja "oportunidades" é o de leads."""
    if tipo == "oportunidades":
        return "modelo-oportunidades.csv", _MODELO_OPORTUNIDADES
    return "modelo-leads.csv", _MODELO_LEADS


@dataclass
class Planilha:
    linhas: list[dict[str, str]]
    ignoradas: list[str]


def ler(arquivo: UploadFile | None, colunas: dict[str, str]) -> Planilha:
    conteudo = b"" if arquivo is None else arquivo.file.read(TAMANHO_MAXIMO + 1)
    if not conteudo:
        raise invalido("Escolha a planilha (.xlsx ou .csv).")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise invalido("Arquivo maior que 5 MB. Divida em partes.")
    nome = (arquivo.filename or "").lower()
    if nome.endswith(".xls"):
        raise invalido("Esse é o formato antigo do Excel (.xls). Salve como .xlsx (Arquivo > Salvar como) e envie de novo.")
    # .xlsx é um arquivo zip (começa com PK): vale o conteúdo, não só o nome.
    bruto = planilha_excel.ler(conteudo) if nome.endswith(".xlsx") or conteudo[:2] == b"PK" else leitor_csv.ler(conteudo)
    if len(bruto) < 2:
        raise invalido("A planilha precisa de uma linha de títulos e pelo menos uma linha de dados.")

    cabecalho = bruto[0]
    campos: list[str | None] = []
    ignoradas: list[str] = []
    for titulo in cabecalho:
        campo = colunas.get(texto.chave(titulo))
        if campo is None and titulo.strip():
            ignoradas.append(titulo.strip())
        campos.append(campo)
    if all(c is None for c in campos):
        raise invalido("Nenhuma coluna reconhecida. Baixe a planilha modelo e use os mesmos títulos.")
    linhas = []
    for linha in bruto[1:]:
        # As linhas de exemplo da planilha modelo (código começando por EXEMPLO) não são dados do cliente.
        if "codigoExterno" in campos and len(linha) > campos.index("codigoExterno") \
                and linha[campos.index("codigoExterno")].strip().upper().startswith(planilha_excel.PREFIXO_EXEMPLO):
            continue
        m: dict[str, str] = {}
        for campo, valor in zip(campos, linha):
            # Duas colunas para o mesmo campo: vale a primeira.
            if campo is not None and campo not in m:
                m[campo] = valor
        linhas.append(m)
    if not linhas:
        raise invalido("A planilha só tem as linhas de exemplo. Preencha a partir da linha 2 e envie de novo.")
    return Planilha(linhas, ignoradas)
