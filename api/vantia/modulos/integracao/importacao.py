"""Importação de planilha CSV (salva do Excel ou exportada de outro CRM). Usa a mesma regra da API
de integração. As colunas são reconhecidas pelo nome (com ou sem acento, vários sinônimos)."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import UploadFile

from vantia.modulos.integracao import leitor_csv, texto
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
        raise invalido("Escolha um arquivo .csv.")
    if len(conteudo) > TAMANHO_MAXIMO:
        raise invalido("Arquivo maior que 5 MB. Divida em partes.")
    nome = (arquivo.filename or "").lower()
    if nome.endswith((".xlsx", ".xls")):
        raise invalido("Salve a planilha como CSV no Excel (Arquivo > Salvar como > CSV) e envie de novo.")
    bruto = leitor_csv.ler(conteudo)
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
        m: dict[str, str] = {}
        for campo, valor in zip(campos, linha):
            # Duas colunas para o mesmo campo: vale a primeira.
            if campo is not None and campo not in m:
                m[campo] = valor
        linhas.append(m)
    return Planilha(linhas, ignoradas)
