"""Planilha do Excel (.xlsx): o modelo que o cliente baixa e a leitura do que ele envia de volta.

O modelo é feito para quem nunca viu o sistema preencher sem errar:
- aba de dados com os títulos em destaque, as colunas obrigatórias marcadas, largura certa, primeira linha
  congelada, um comentário em cada título e LISTAS DE ESCOLHA (status, etapa do funil, tipo, responsável)
  montadas com os dados da própria empresa;
- duas linhas de exemplo, em cinza, com o código começando por "EXEMPLO": a importação pula essas linhas,
  então não faz mal o cliente esquecer de apagar;
- aba "Como preencher" explicando coluna por coluna.

A leitura devolve a mesma lista de linhas que o leitor de CSV devolve, para o resto da importação não mudar.
"""
from __future__ import annotations

import datetime as dt
import io
import time
import zipfile
from decimal import Decimal

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from vantia.nucleo.erros import NegocioException, invalido

PREFIXO_EXEMPLO = "EXEMPLO"
MAX_LINHAS = 5000
# Travas da leitura (planilha "bomba": poucos KB compactados que viram dezenas de MB e milhões de linhas vazias).
MAX_DESCOMPRIMIDO = 30 * 1024 * 1024   # soma do tamanho descomprimido de todas as partes do .xlsx
MAX_PARTES = 500                       # arquivos dentro do .xlsx
MAX_PERCORRIDAS = 20_000               # linhas percorridas, contando as vazias
MAX_COLUNAS = 200                      # colunas por linha
MAX_CELULAS = 500_000                  # células (com ou sem valor) numa aba
TEMPO_MAXIMO = 20.0                    # segundos lendo a planilha

_MARINHO = "0B1F3A"
_CIANO = "0FB5D6"
_CINZA_TEXTO = "8A94A6"
_FUNDO_EXEMPLO = "F3F5F8"
_FUNDO_DICA = "EAF7FB"
_LINHA = Side(style="thin", color="D9DEE7")

# (título, largura, obrigatória, o que colocar, exemplo 1, exemplo 2, lista de escolha: chave em `listas` ou None)
_LEADS = [
    ("Código externo", 18, False, "O código do registro no seu sistema antigo (ou um número seu). É o que evita duplicar: "
     "importar de novo com o mesmo código ATUALIZA o lead em vez de criar outro. Pode ficar em branco.", "EXEMPLO-1", "EXEMPLO-2", None),
    ("Razão social", 34, True, "Nome da empresa interessada. É a única coluna obrigatória.", "Padaria Central LTDA", "Oficina do Zé ME", None),
    ("CNPJ", 22, False, "Com ou sem pontuação. Ajuda a achar a empresa se ela já for cliente.", "12.345.678/0001-90", "", None),
    ("Contato", 22, False, "Nome da pessoa com quem falar.", "Joana Lima", "José Silva", None),
    ("Telefone", 18, False, "Com DDD, com ou sem pontuação.", "(11) 99999-0000", "11 3333-4444", None),
    ("E-mail", 28, False, "E-mail do contato.", "joana@padaria.com", "", None),
    ("Interesse", 22, False, "O produto ou serviço que a empresa quer.", "Link dedicado", "Telefonia", None),
    ("Status", 16, False, "Escolha na lista. Em branco = Novo.", "Novo", "Em contato", "status_lead"),
    ("Campanha", 18, False, "De qual campanha veio (se houver).", "Black Friday", "", None),
    ("Origem", 16, False, "Por onde chegou: site, indicação, feira, telefone...", "Site", "Indicação", None),
    ("Observações", 40, False, "Qualquer anotação útil para quem vai atender.", "Pediu contato à tarde", "", None),
    ("Responsável", 30, False, "E-mail de quem vai cuidar do lead (escolha na lista). Em branco = quem está importando.",
     "", "", "responsaveis"),
]

_OPORTUNIDADES = [
    ("Código externo", 18, False, "O código do negócio no seu sistema antigo. Evita duplicar: importar de novo com o mesmo "
     "código ATUALIZA em vez de criar outro. Pode ficar em branco.", "EXEMPLO-1", "EXEMPLO-2", None),
    ("Título", 36, False, "Nome do negócio. Em branco, o sistema monta com o produto e a empresa.", "Link 200MB - Padaria Central", "", None),
    ("Empresa", 32, True, "Nome do cliente. Obrigatório quando não há título nem produto.", "Padaria Central LTDA", "Oficina do Zé ME", None),
    ("CNPJ", 22, False, "Com ou sem pontuação. A empresa é achada pelo CNPJ e cadastrada se não existir.", "12.345.678/0001-90", "", None),
    ("Contato", 22, False, "Nome da pessoa com quem negociar.", "Joana Lima", "José Silva", None),
    ("Telefone", 18, False, "Com DDD.", "(11) 99999-0000", "", None),
    ("E-mail", 28, False, "E-mail do contato.", "joana@padaria.com", "", None),
    ("Produto", 22, False, "O que está sendo vendido.", "Link dedicado", "Telefonia", None),
    ("Tipo", 16, False, "Escolha na lista.", "Nova venda", "", "tipos"),
    ("Etapa", 24, False, "Em que etapa do funil o negócio está (escolha na lista). Em branco = a primeira.", "", "", "etapas"),
    ("Status", 14, False, "Aberta, Ganha ou Perdida. Em branco = Aberta.", "Aberta", "Ganha", "status_op"),
    ("Motivo perda", 22, False, "Só para negócio Perdido.", "", "", None),
    ("Mensalidade", 16, False, "Valor por mês. Pode escrever 1.200,50 ou 1200.5.", "1.200,00", "350,00", None),
    ("Instalação", 16, False, "Valor cobrado uma vez (instalação, taxa inicial ou venda avulsa).", "500,00", "", None),
    ("Valor total", 16, False, "Valor total do contrato.", "14.900,00", "4.200,00", None),
    ("Previsão fechamento", 20, False, "Data em que deve fechar: 31/12/2026.", "31/12/2026", "", None),
    ("Fechada em", 16, False, "Só para Ganha ou Perdida: a data em que fechou de verdade. Sem ela, vale o dia da importação.", "", "10/05/2026", None),
    ("Origem", 16, False, "Por onde chegou.", "Site", "", None),
    ("Responsável", 30, False, "E-mail do vendedor (escolha na lista). Em branco = quem está importando.", "", "", "responsaveis"),
]

_COLUNAS = {"leads": _LEADS, "oportunidades": _OPORTUNIDADES}
_NOME_ABA = {"leads": "Leads", "oportunidades": "Oportunidades"}


def gerar_modelo(tipo: str, listas: dict[str, list[str]]) -> bytes:
    """Monta o .xlsx modelo. `listas` traz as opções da empresa: etapas, tipos, responsaveis."""
    tipo = "oportunidades" if tipo == "oportunidades" else "leads"
    colunas = _COLUNAS[tipo]
    opcoes = {"status_lead": ["Novo", "Em contato", "Qualificado", "Descartado"], "status_op": ["Aberta", "Ganha", "Perdida"], **listas}

    wb = Workbook()
    ws = wb.active
    ws.title = _NOME_ABA[tipo]
    listas_ws = wb.create_sheet("Listas")
    listas_ws.sheet_state = "hidden"

    titulo_obrig = PatternFill("solid", fgColor=_MARINHO)
    titulo_opc = PatternFill("solid", fgColor="2A3B55")
    fundo_ex = PatternFill("solid", fgColor=_FUNDO_EXEMPLO)
    borda = Border(left=_LINHA, right=_LINHA, top=_LINHA, bottom=_LINHA)

    n_listas = 0
    for c, (titulo, largura, obrig, dica, ex1, ex2, lista) in enumerate(colunas, start=1):
        letra = get_column_letter(c)
        cel = ws.cell(row=1, column=c, value=titulo)
        cel.font = Font(bold=True, color="FFFFFF", size=11)
        cel.fill = titulo_obrig if obrig else titulo_opc
        cel.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        cel.border = borda
        cel.comment = Comment(("OBRIGATÓRIA. " if obrig else "Opcional. ") + dica, "Vantia")
        cel.comment.width, cel.comment.height = 320, 110
        ws.column_dimensions[letra].width = largura
        for linha, ex in ((2, ex1), (3, ex2)):
            e = ws.cell(row=linha, column=c, value=ex or None)
            e.font = Font(italic=True, color=_CINZA_TEXTO)
            e.fill = fundo_ex
            e.border = borda
        # A coluna inteira como TEXTO: CNPJ, telefone e código não perdem zero à esquerda nem viram número científico.
        for linha in range(2, 502):
            ws.cell(row=linha, column=c).number_format = "@"
        valores = opcoes.get(lista) if lista else None
        if valores:
            n_listas += 1
            col_lista = get_column_letter(n_listas)
            for i, v in enumerate(valores[:200], start=1):
                listas_ws[f"{col_lista}{i}"] = v
                # Sempre TEXTO: nome de etapa ou e-mail começando com "=" não vira fórmula no Excel de quem baixa.
                listas_ws[f"{col_lista}{i}"].data_type = "s"
            dv = DataValidation(type="list", formula1=f"=Listas!${col_lista}$1:${col_lista}${min(len(valores), 200)}", allow_blank=True,
                                showErrorMessage=False)   # é uma ajuda, não uma trava: dá para digitar outro valor
            dv.promptTitle, dv.prompt, dv.showInputMessage = titulo, "Escolha na lista (ou digite).", True
            ws.add_data_validation(dv)
            dv.add(f"{letra}2:{letra}{MAX_LINHAS + 1}")

    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(colunas))}1"
    ws.sheet_view.zoomScale = 110

    # ---------------- aba de instruções
    ajuda = wb.create_sheet("Como preencher")
    ajuda.sheet_view.showGridLines = False
    ajuda.column_dimensions["A"].width = 24
    ajuda.column_dimensions["B"].width = 14
    ajuda.column_dimensions["C"].width = 78
    ajuda.column_dimensions["D"].width = 30
    ajuda["A1"] = f"Como preencher a planilha de {_NOME_ABA[tipo].lower()}"
    ajuda["A1"].font = Font(bold=True, size=16, color=_MARINHO)
    ajuda.merge_cells("A1:D1")
    ajuda.row_dimensions[1].height = 30
    passos = [
        f"1. Preencha a aba “{_NOME_ABA[tipo]}”: uma linha para cada {'lead' if tipo == 'leads' else 'negócio'}. Não mude os títulos da primeira linha.",
        "2. As duas linhas cinza são exemplos. Pode apagar ou deixar: linha com código começando por EXEMPLO não é importada.",
        "3. Só a coluna de título mais escuro é obrigatória. O resto, preencha o que tiver.",
        "4. Salve o arquivo e envie pelo botão “Importar planilha” do Vantia. Não precisa converter para CSV.",
        "5. Deu erro em alguma linha? O Vantia mostra a linha e o motivo; corrija só essas e envie de novo. As outras já entraram.",
    ]
    for i, p in enumerate(passos, start=3):
        cel = ajuda.cell(row=i, column=1, value=p)
        cel.alignment = Alignment(wrap_text=True, vertical="top")
        cel.fill = PatternFill("solid", fgColor=_FUNDO_DICA)
        ajuda.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
        ajuda.row_dimensions[i].height = 22
    topo = 3 + len(passos) + 1
    for c, t in enumerate(("Coluna", "Obrigatória?", "O que colocar", "Exemplo"), start=1):
        cel = ajuda.cell(row=topo, column=c, value=t)
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = titulo_obrig
        cel.border = borda
        cel.alignment = Alignment(vertical="center", indent=1)
    ajuda.row_dimensions[topo].height = 24
    for i, (titulo, _l, obrig, dica, ex1, _e2, lista) in enumerate(colunas, start=topo + 1):
        valores = opcoes.get(lista) if lista else None
        extra = "" if not valores or lista == "responsaveis" else " Opções: " + ", ".join(valores[:12]) + ("…" if len(valores) > 12 else "") + "."
        for c, v in enumerate((titulo, "Sim" if obrig else "Não", dica + extra, ex1 or "—"), start=1):
            cel = ajuda.cell(row=i, column=c, value=v)
            cel.alignment = Alignment(wrap_text=True, vertical="top", indent=1)
            cel.border = borda
            if c == 1:
                cel.font = Font(bold=True, color=_MARINHO)
            if c == 2 and obrig:
                cel.font = Font(bold=True, color="B42318")
        ajuda.row_dimensions[i].height = max(18, 15 * (1 + len(dica + extra) // 80))
    fim = topo + len(colunas) + 2
    regras = ["Datas: 31/12/2026 ou 2026-12-31.", "Valores: 1.200,50 ou 1200.5 (sem R$).",
              "Responsável: o e-mail de um usuário ativo do Vantia. Em branco, fica com quem importa."
              + (" Para deixar na fila de distribuição, escreva: sem responsavel." if tipo == "leads" else ""),
              "Limite: 5.000 linhas e 5 MB por arquivo. Mais que isso, divida em dois."]
    ajuda.cell(row=fim, column=1, value="Regras rápidas").font = Font(bold=True, size=12, color=_MARINHO)
    for i, r in enumerate(regras, start=fim + 1):
        ajuda.cell(row=i, column=1, value="• " + r).alignment = Alignment(wrap_text=True, vertical="top")
        ajuda.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4)
        ajuda.row_dimensions[i].height = 20
    ws.sheet_properties.tabColor = _CIANO
    wb.active = 0

    saida = io.BytesIO()
    wb.save(saida)
    return saida.getvalue()


def _texto(v) -> str:
    """Valor da célula como o cliente o vê: data em dd/mm/aaaa, número sem ".0", texto sem espaços nas pontas."""
    if v is None:
        return ""
    if isinstance(v, dt.datetime):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, dt.date):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else format(Decimal(repr(v)), "f")
    return str(v).strip()


def ler(conteudo: bytes) -> list[list[str]]:
    """Linhas da primeira aba visível com dados (títulos + dados), já sem as linhas totalmente vazias."""
    inicio = time.monotonic()
    _conferir_pacote(conteudo)
    try:
        wb = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001  arquivo corrompido, com senha ou que não é planilha
        raise invalido("Não consegui abrir essa planilha. Envie um arquivo do Excel (.xlsx) sem senha, ou um .csv.") from None
    try:
        aba = next((w for w in wb.worksheets if w.sheet_state == "visible" and w.title in _NOME_ABA.values()), None) \
            or next((w for w in wb.worksheets if w.sheet_state == "visible"), None)
        if aba is None:
            raise invalido("A planilha não tem nenhuma aba visível.")
        # O tamanho que o arquivo DIZ ter não vale (dá para declarar 1 milhão de linhas por 16 mil colunas num
        # arquivo minúsculo): as linhas saem do tamanho das células que existem de verdade.
        aba.reset_dimensions()
        linhas: list[list[str]] = []
        percorridas = 0
        try:
            for bruta in aba.iter_rows(values_only=True):
                # Conta TODA linha percorrida (vazia também): a planilha "bomba" é feita de linhas vazias.
                percorridas += 1
                if percorridas > MAX_PERCORRIDAS:
                    raise invalido(f"A planilha tem linhas demais (mais de {MAX_PERCORRIDAS}, contando as vazias). "
                                   "Apague as linhas vazias do fim ou divida em partes.")
                if len(bruta) > MAX_COLUNAS:
                    raise invalido(f"A planilha tem colunas demais (mais de {MAX_COLUNAS}). Apague as colunas vazias à direita.")
                if percorridas % 200 == 0 and time.monotonic() - inicio > TEMPO_MAXIMO:
                    raise invalido("A planilha demorou demais para ser lida. Divida em partes menores.")
                linha = [_texto(v) for v in bruta]
                while linha and linha[-1] == "":
                    linha.pop()
                if linha:
                    linhas.append(linha)
                if len(linhas) > MAX_LINHAS + 1:
                    raise invalido(f"A planilha tem mais de {MAX_LINHAS} linhas. Divida em partes.")
        except NegocioException:
            raise
        except Exception:  # noqa: BLE001  XML da aba estragado no meio do caminho
            raise invalido("Não consegui ler essa planilha. Salve de novo como .xlsx (ou .csv) e envie outra vez.") from None
        return linhas
    finally:
        wb.close()


def _conferir_pacote(conteudo: bytes) -> None:
    """O .xlsx é um zip: soma o tamanho DESCOMPRIMIDO declarado de cada parte ANTES de abrir qualquer uma.
    (O leitor de zip do Python nunca entrega mais bytes do que o declarado, então o teto vale de verdade.)"""
    try:
        z = zipfile.ZipFile(io.BytesIO(conteudo))
    except Exception:  # noqa: BLE001  não é zip: o load_workbook dá a mensagem de sempre
        return
    with z:
        partes = z.infolist()
        if len(partes) > MAX_PARTES or sum(p.file_size for p in partes) > MAX_DESCOMPRIMIDO:
            raise invalido(f"Planilha grande demais depois de aberta (mais de {MAX_DESCOMPRIMIDO // (1024 * 1024)} MB). "
                           "Apague as linhas e colunas vazias, ou divida em partes.")
        # Conta as linhas e as células no XML cru de cada parte, antes de entregar ao leitor de planilha: linha
        # repetida (o mesmo número milhares de vezes) o leitor engole sem devolver nada, e nenhum limite de
        # "linhas percorridas" a enxergaria. Contar bytes é rápido (milissegundos para dezenas de MB).
        for p in partes:
            if not p.filename.lower().endswith(".xml"):
                continue
            linhas = celulas = 0
            resto = b""
            try:
                with z.open(p) as f:
                    while bloco := f.read(1024 * 1024):
                        dados = resto + bloco
                        linhas += dados.count(b"<row") + dados.count(b":row")
                        celulas += dados.count(b"<c ") + dados.count(b"<c>") + dados.count(b":c ") + dados.count(b":c>")
                        resto = dados[-4:]
                        # O que ficou no "resto" pode ser contado de novo no próximo bloco: desconta.
                        linhas -= resto.count(b"<row") + resto.count(b":row")
                        celulas -= resto.count(b"<c ") + resto.count(b"<c>") + resto.count(b":c ") + resto.count(b":c>")
            except Exception:  # noqa: BLE001  parte corrompida: o load_workbook dá a mensagem de sempre
                return
            if linhas > MAX_PERCORRIDAS:
                raise invalido(f"A planilha tem linhas demais (mais de {MAX_PERCORRIDAS}, contando as vazias). "
                               "Apague as linhas vazias do fim ou divida em partes.")
            if celulas > MAX_CELULAS:
                raise invalido("A planilha tem células demais. Apague as linhas e colunas vazias, ou divida em partes.")
