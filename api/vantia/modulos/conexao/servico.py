"""Conexões com o sistema do próprio cliente: o Vantia entra na API dele e BUSCA leads e oportunidades.

É o caminho inverso das chaves de API (lá o outro sistema manda; aqui o Vantia vai buscar).

- Conexão: endereço base + como entrar (sem nada, uma chave num cabeçalho, ou um login que devolve token
  no corpo ou um cookie de sessão).
- Busca: um endereço da conexão que devolve uma lista em JSON + o mapa "campo do Vantia <- campo de lá".
  Grava pelo mesmo caminho da importação por API/planilha: o `codigoExterno` evita duplicar e um
  registro com erro não desfaz os outros.
- Os segredos (chave, usuário e senha do login) ficam cifrados pelo cofre e nunca voltam para a tela.
- Só GET no sistema do cliente (e o POST do login). O Vantia não altera nada lá.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import urljoin

import httpx
from sqlalchemy import text

from vantia.modulos.contato import recebimento as contatos_recebidos
from vantia.modulos.contato.recebimento import ContatoEntrada
from vantia.modulos.contrato import recebimento as contratos_recebidos
from vantia.modulos.contrato.recebimento import ContratoEntrada
from vantia.modulos.faturamento import recebimento as faturamento_recebido
from vantia.modulos.faturamento.recebimento import FaturamentoEntrada
from vantia.modulos.integracao import recebimento
from vantia.modulos.integracao.recebimento import LeadEntrada, OportunidadeEntrada
from vantia.modulos.webhooks.servico import _auditar
from vantia.nucleo import acesso, rede, seguranca
from vantia.nucleo.acesso import UsuarioLogado, eu
from vantia.nucleo.comum import agora, exigir, max_tam, texto, um_de
from vantia.nucleo.db import como_empresa, como_sistema, db
from vantia.nucleo.erros import NegocioException, invalido

log = logging.getLogger("vantia.conexao")

TEMPO_LIMITE = 20.0
MAX_POR_EMPRESA = 10
MAX_BUSCAS = 10
MAX_RESPOSTA = 20 * 1024 * 1024  # 20 MB
MAX_REGISTROS = recebimento.MAXIMO
AUTENTICACOES = ("NENHUMA", "CABECALHO", "LOGIN")

# Campos que cada destino aceita (os mesmos da API de integração), com o nome que aparece na tela.
DESTINOS: dict[str, dict] = {
    "LEADS": {"nome": "Leads", "modelo": LeadEntrada, "gravar": recebimento.leads, "campos": [
        ("codigoExterno", "Código no outro sistema (evita duplicar)"), ("razaoSocial", "Empresa / razão social"),
        ("cnpj", "CNPJ"), ("contatoNome", "Nome do contato"), ("telefone", "Telefone"), ("email", "E-mail"),
        ("interesse", "Interesse"), ("status", "Status"), ("campanha", "Campanha"), ("origem", "Origem"),
        ("observacoes", "Observações"), ("responsavel", "Responsável (e-mail ou nome do usuário)")]},
    "OPORTUNIDADES": {"nome": "Oportunidades", "modelo": OportunidadeEntrada, "gravar": recebimento.oportunidades, "campos": [
        ("codigoExterno", "Código no outro sistema (evita duplicar)"), ("titulo", "Título"), ("empresa", "Empresa (cliente)"),
        ("cnpj", "CNPJ"), ("contato", "Nome do contato"), ("telefone", "Telefone"), ("email", "E-mail"),
        ("produto", "Produto"), ("tipo", "Tipo"), ("etapa", "Etapa do funil"), ("status", "Status"),
        ("motivoPerda", "Motivo da perda"), ("mensalidade", "Mensalidade"), ("instalacao", "Instalação / valor único"),
        ("valor", "Valor total"), ("previsaoFechamento", "Previsão de fechamento"),
        ("dataFechamento", "Data de fechamento (quando foi ganha ou perdida)"), ("origem", "Origem"),
        ("responsavel", "Responsável (e-mail ou nome do usuário)")]},
    "CONTATOS": {"nome": "Contatos (pessoas dos clientes)", "modelo": ContatoEntrada, "gravar": contatos_recebidos.contatos, "campos": [
        ("codigoExterno", "Código no outro sistema (evita duplicar)"), ("nome", "Nome da pessoa"),
        ("empresa", "Empresa (cliente)"), ("cnpj", "CNPJ"), ("email", "E-mail"), ("telefone", "Telefone fixo"),
        ("celular", "Celular"), ("ramal", "Ramal"), ("cargo", "Cargo"), ("departamento", "Departamento / setor"),
        ("papeis", "Papéis (Legal, Cobrança, Autorização, Instalação)"), ("papelLegal", "É o contato legal? (sim/não)"),
        ("papelCobranca", "É o contato de cobrança? (sim/não)"), ("papelAutorizacao", "É o contato de autorização? (sim/não)"),
        ("papelInstalacao", "É o contato de instalação? (sim/não)"), ("observacoes", "Observações"),
        ("responsavel", "Responsável (e-mail ou nome do usuário)")]},
    "CONTRATOS": {"nome": "Contratos", "modelo": ContratoEntrada, "gravar": contratos_recebidos.contratos, "campos": [
        ("codigoExterno", "Código no outro sistema (evita duplicar)"), ("empresa", "Empresa (cliente)"), ("cnpj", "CNPJ"),
        ("numero", "Número do contrato"), ("produto", "Produto contratado"), ("valorMensal", "Valor mensal"),
        ("valorInstalacao", "Instalação / valor único"), ("quantidade", "Quantidade"), ("dataInicio", "Data de início (ativação)"),
        ("prazoMeses", "Prazo em meses"), ("renovacaoAutomatica", "Renova sozinho? (sim/não)"),
        ("status", "Status (Ativo, Encerrado ou Cancelado)"), ("dataFim", "Data de encerramento"),
        ("observacoes", "Observações")]},
    "FATURAMENTO": {"nome": "Faturamento mensal", "modelo": FaturamentoEntrada, "gravar": faturamento_recebido.faturamentos, "campos": [
        ("empresa", "Empresa (cliente)"), ("cnpj", "CNPJ"), ("mes", "Mês (ex.: 2026-07 ou 07/2026)"),
        ("valor", "Valor faturado no mês"), ("contrato", "Contrato (número ou código no outro sistema)"),
        ("origem", "Origem")]},
}


def campos_dos_destinos() -> dict:
    return {k: {"nome": d["nome"], "campos": [{"campo": c, "nome": n} for c, n in d["campos"]]} for k, d in DESTINOS.items()}


# ---------------------------------------------------------------- leitura de JSON


def no_caminho(dado, caminho: str | None):
    """Valor em "a.b.0.c" dentro de um JSON. None se não existir. Caminho vazio = o próprio dado."""
    if caminho is None or not caminho.strip():
        return dado
    for parte in caminho.strip().split("."):
        if isinstance(dado, dict):
            dado = dado.get(parte)
        elif isinstance(dado, list) and parte.isdigit() and int(parte) < len(dado):
            dado = dado[int(parte)]
        else:
            return None
        if dado is None:
            return None
    return dado


def _caminhos(item, prefixo: str = "", nivel: int = 0) -> list[str]:
    """Os campos de um registro, com os de dentro ("responsavel.email"), para a tela oferecer no mapa."""
    if not isinstance(item, dict):
        return []
    achados = []
    for k, v in item.items():
        nome = f"{prefixo}{k}"
        if isinstance(v, dict) and nivel < 2:
            achados += _caminhos(v, nome + ".", nivel + 1)
        elif not isinstance(v, (dict, list)):
            achados.append(nome)
    return achados[:200]


def _como_texto(v) -> str | None:
    if isinstance(v, list):
        # Lista de valores simples (ex.: os papéis do contato) vira texto separado por vírgula.
        partes = [_como_texto(x) for x in v if not isinstance(x, (dict, list))]
        return ", ".join(p for p in partes if p) or None
    if v is None or isinstance(v, dict):
        return None
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


# ---------------------------------------------------------------- chamada ao sistema do cliente


_COM_ESQUEMA = re.compile(r"[a-zA-Z][a-zA-Z0-9+.\-]*:")


def _url(base: str, caminho: str | None) -> str:
    c = (caminho or "").strip()
    if _COM_ESQUEMA.match(c):
        # Endereço completo só vale para a MESMA origem da conexão (esquema + nome + porta): a chave da conexão
        # não sai por http quando a conexão é https, nem vai para outra porta do mesmo servidor.
        if not rede.mesma_origem(c, base):
            raise invalido("O endereço da busca tem de ser do mesmo sistema da conexão (mesmo https://, nome e porta).")
        return c
    final = urljoin(base.rstrip("/") + "/", c.lstrip("/\\"))
    if not rede.mesma_origem(final, base):  # cinto e suspensório: o caminho nunca muda o destino
        raise invalido("O endereço da busca tem de ser do mesmo sistema da conexão (mesmo https://, nome e porta).")
    return final


def _pedir(metodo: str, url: str, *, cabecalhos: dict | None = None, corpo: dict | None = None) -> httpx.Response:
    """A única porta de saída (os testes trocam esta função). A trava mora em vantia/nucleo/rede.py: endereço
    público conferido a cada chamada, conexão no IP conferido, sem redirecionamento, e a resposta é cortada
    ao passar de MAX_RESPOSTA (não é baixada inteira antes de conferir)."""
    return rede.pedir(metodo, url, cabecalhos={"Accept": "application/json", "User-Agent": "Vantia-CRM-Conexao/1", **(cabecalhos or {})},
                      json=corpo, tempo=TEMPO_LIMITE, tempo_total=TEMPO_LIMITE * 3, max_resposta=MAX_RESPOSTA)


def _chamar(metodo: str, url: str, **kw) -> httpx.Response:
    grande = NegocioException(502, "A resposta do sistema é grande demais (mais de 20 MB). Busque em partes menores.")
    try:
        r = _pedir(metodo, url, **kw)
    except NegocioException:
        raise
    except rede.RespostaGrande:
        raise grande from None
    except httpx.TimeoutException:
        raise NegocioException(502, f"O sistema não respondeu em {int(TEMPO_LIMITE)} segundos.") from None
    except Exception as e:  # noqa: BLE001
        raise NegocioException(502, f"Não foi possível conectar ao sistema ({type(e).__name__}). Confira o endereço.") from None
    if len(r.content) > MAX_RESPOSTA:
        raise grande
    return r


def _json(r: httpx.Response, oque: str):
    try:
        return r.json()
    except ValueError:
        raise NegocioException(502, f"{oque} não respondeu em JSON (status {r.status_code}).") from None


def _cabecalhos(c) -> dict:
    """Monta a autenticação da conexão. No LOGIN, entra a cada busca (o token não fica guardado)."""
    modo = c["autenticacao"]
    if modo == "NENHUMA":
        return {}
    segredo = seguranca.decifrar(c["segredo"])
    nome = c["cabecalho"] or "Authorization"
    if modo == "CABECALHO":
        if not segredo:
            raise invalido("A conexão está sem a chave. Edite e informe a chave de novo.")
        return {nome: segredo}
    try:
        corpo = json.loads(segredo or "")
    except ValueError:
        raise invalido("A conexão está sem os dados de login. Edite e informe de novo.") from None
    r = _chamar("POST", _url(c["url_base"], c["login_caminho"]), corpo=corpo)
    if r.status_code >= 400:
        raise NegocioException(502, f"O login no sistema foi recusado (status {r.status_code}). Confira usuário e senha.")
    try:
        token = no_caminho(r.json(), c["login_campo"] or "token")
    except ValueError:
        token = None
    if isinstance(token, str) and token:
        return {nome: token if nome.lower() != "authorization" or " " in token else "Bearer " + token}
    # Sistemas que guardam a sessão num cookie (não devolvem token no corpo): o cookie do login vai nas buscas.
    biscoitos = "; ".join(f"{k}={v}" for k, v in r.cookies.items())
    if biscoitos:
        return {"Cookie": biscoitos}
    raise NegocioException(502, f"O login funcionou, mas não achamos o token no campo \"{c['login_campo'] or 'token'}\" "
                                "da resposta, nem um cookie de sessão.")


def _buscar_lista(c, caminho: str, lista_em: str | None) -> list:
    r = _chamar("GET", _url(c["url_base"], caminho), cabecalhos=_cabecalhos(c))
    if r.status_code in (401, 403):
        raise NegocioException(502, f"O sistema recusou o acesso (status {r.status_code}). Confira a chave ou o login da conexão.")
    if r.status_code >= 400:
        raise NegocioException(502, f"O sistema respondeu com erro (status {r.status_code}) em {caminho}.")
    lista = no_caminho(_json(r, "O sistema"), lista_em)
    if isinstance(lista, dict) and not (lista_em or "").strip():
        # Ajuda: muitas APIs embrulham a lista ({"content": [...]}, {"data": [...]}).
        dentro = [k for k, v in lista.items() if isinstance(v, list)]
        dica = f" A lista parece estar no campo \"{dentro[0]}\"." if dentro else ""
        raise invalido("A resposta não é uma lista: informe em qual campo ela está." + dica)
    if not isinstance(lista, list):
        raise invalido(f"Não achamos uma lista no campo \"{lista_em}\" da resposta.")
    return lista


# ---------------------------------------------------------------- conexões


def _dto_busca(b) -> dict:
    return {"id": b["id"], "conexaoId": b["conexao_id"], "destino": b["destino"], "caminho": b["caminho"],
            "listaEm": b["lista_em"], "mapa": b["mapa"], "automatica": b["automatica"],
            "criarEtapas": b["criar_etapas"], "ultimaEm": b["ultima_em"],
            "ultimoResultado": b["ultimo_resultado"], "ultimoOk": b["ultimo_ok"]}


def _dto(c, buscas: list) -> dict:
    return {"id": c["id"], "nome": c["nome"], "urlBase": c["url_base"], "autenticacao": c["autenticacao"],
            "cabecalho": c["cabecalho"], "temSegredo": c["segredo"] is not None, "loginCaminho": c["login_caminho"],
            "loginCampo": c["login_campo"], "ativo": c["ativo"], "criadoEm": c["criado_em"],
            "buscas": [_dto_busca(b) for b in buscas if b["conexao_id"] == c["id"]]}


def listar() -> list[dict]:
    buscas = list(db().execute(text("select * from conexao_buscas order by id")).mappings())
    return [_dto(c, buscas) for c in db().execute(text("select * from conexoes order by id")).mappings()]


def _uma(cid: int):
    c = db().execute(text("select * from conexoes where id = :i"), {"i": cid}).mappings().first()
    if c is None:
        raise NegocioException.nao_encontrado("Conexão")
    return c


def _dto_da(cid: int) -> dict:
    buscas = list(db().execute(text("select * from conexao_buscas where conexao_id = :i order by id"), {"i": cid}).mappings())
    return _dto(_uma(cid), buscas)


def _validar(d: dict, atual=None) -> dict:
    """Confere e normaliza os dados da conexão. `segredo` None = manter o que já está guardado."""
    nome = max_tam(exigir(texto(d.get("nome")), "Dê um nome para a conexão."), 80, "Nome muito longo.")
    url = max_tam(exigir(texto(d.get("url_base")), "Informe o endereço do sistema."), 500, "Endereço muito longo.").rstrip("/")
    modo = um_de(texto(d.get("autenticacao")) or "NENHUMA", AUTENTICACOES, "Forma de acesso inválida.")
    # Com chave ou login, só https: por http a credencial passaria em claro pela internet.
    # (No desenvolvimento local, com a rede interna liberada, http continua valendo.)
    rede.conferir_url(url, so_https=modo != "NENHUMA" and not rede.rede_interna_liberada(), ao_salvar=True)
    cabecalho = max_tam(texto(d.get("cabecalho")), 80, "Nome do cabeçalho muito longo.")
    login_caminho = max_tam(texto(d.get("login_caminho")), 300, "Endereço de login muito longo.")
    login_campo = max_tam(texto(d.get("login_campo")), 120, "Campo do token muito longo.")
    segredo = d.get("segredo")
    guardado = None if atual is None or atual["autenticacao"] != modo else atual["segredo"]
    if modo == "NENHUMA":
        cifrado, cabecalho, login_caminho, login_campo = None, None, None, None
    elif modo == "CABECALHO":
        cabecalho = exigir(cabecalho, "Informe o nome do cabeçalho (ex.: X-Api-Key ou Authorization).")
        if segredo is not None and str(segredo).strip():
            cifrado = seguranca.cifrar(str(segredo).strip())
        elif guardado is not None:
            cifrado = guardado
        else:
            raise invalido("Informe a chave de acesso.")
        login_caminho, login_campo = None, None
    else:
        exigir(login_caminho, "Informe o endereço de login (ex.: /api/auth/login).")
        if segredo is not None and str(segredo).strip():
            try:
                corpo = json.loads(str(segredo))
            except ValueError:
                raise invalido("Os dados de login precisam estar em JSON, ex.: {\"usuario\": \"...\", \"senha\": \"...\"}") from None
            if not isinstance(corpo, dict) or not corpo:
                raise invalido("Os dados de login precisam ser um objeto JSON com usuário e senha.")
            cifrado = seguranca.cifrar(json.dumps(corpo, ensure_ascii=False))
        elif guardado is not None:
            cifrado = guardado
        else:
            raise invalido("Informe os dados de login (usuário e senha).")
    return {"n": nome, "u": url, "a": modo, "c": cabecalho, "s": cifrado, "lc": login_caminho, "lf": login_campo}


def criar(d: dict) -> dict:
    v = _validar(d)
    if db().execute(text("select count(*) from conexoes")).scalar_one() >= MAX_POR_EMPRESA:
        raise NegocioException(409, f"Limite de {MAX_POR_EMPRESA} conexões. Exclua uma para criar outra.")
    cid = db().execute(text(
        "insert into conexoes (empresa_id, nome, url_base, autenticacao, cabecalho, segredo, login_caminho, login_campo, "
        "criado_por_id, criado_em) values (:e, :n, :u, :a, :c, :s, :lc, :lf, :p, :em) returning id"),
        {**v, "e": eu().empresa_id, "p": eu().id, "em": agora()}).scalar_one()
    _auditar("CONEXAO", f"Criou a conexão {v['n']} ({v['u']})")
    return _dto_da(cid)


def atualizar(cid: int, d: dict) -> dict:
    atual = _uma(cid)
    v = _validar(d, atual)
    ativo = atual["ativo"] if d.get("ativo") is None else bool(d["ativo"])
    db().execute(text("update conexoes set nome = :n, url_base = :u, autenticacao = :a, cabecalho = :c, segredo = :s, "
                      "login_caminho = :lc, login_campo = :lf, ativo = :at where id = :i"), {**v, "at": ativo, "i": cid})
    _auditar("CONEXAO", f"Alterou a conexão {v['n']}")
    return _dto_da(cid)


def excluir(cid: int) -> None:
    c = _uma(cid)
    db().execute(text("delete from conexoes where id = :i"), {"i": cid})
    _auditar("CONEXAO", f"Excluiu a conexão {c['nome']}")


def testar(cid: int, caminho: str | None, lista_em: str | None) -> dict:
    """Entra no sistema e, se vier um endereço, lê a lista: devolve quantos vieram, os campos e um exemplo.
    Erro de conexão volta como {ok: false, erro} (a tela mostra ao lado do botão), não como falha da chamada."""
    c = _uma(cid)
    try:
        if texto(caminho) is None:
            _cabecalhos(c)  # só confere o acesso
            if c["autenticacao"] == "LOGIN":
                return {"ok": True, "mensagem": "Login aceito."}
            r = _chamar("GET", c["url_base"], cabecalhos=_cabecalhos(c))
            return {"ok": r.status_code < 500, "mensagem": f"O sistema respondeu (status {r.status_code})."}
        lista = _buscar_lista(c, caminho, lista_em)
    except NegocioException as e:
        return {"ok": False, "erro": e.mensagem}
    primeiro = next((x for x in lista if isinstance(x, dict)), None)
    return {"ok": True, "mensagem": f"{len(lista)} registro(s) na resposta.", "total": len(lista),
            "campos": _caminhos(primeiro), "exemplo": primeiro}


# ---------------------------------------------------------------- buscas


def _validar_busca(d: dict) -> dict:
    destino = um_de(exigir(texto(d.get("destino")), "Escolha o que trazer (leads, oportunidades, contatos, contratos ou faturamento)."), DESTINOS, "Destino inválido.")
    caminho = max_tam(exigir(texto(d.get("caminho")), "Informe o endereço que devolve a lista (ex.: /api/leads)."), 500, "Endereço muito longo.")
    lista_em = max_tam(texto(d.get("lista_em")), 120, "Campo da lista muito longo.")
    aceitos = {c for c, _ in DESTINOS[destino]["campos"]}
    mapa = {}
    for k, v in (d.get("mapa") or {}).items():
        if k in aceitos and isinstance(v, str) and v.strip():
            mapa[k] = max_tam(v.strip(), 120, "Nome de campo muito longo no mapa.")
    if not mapa:
        raise invalido("Ligue pelo menos um campo do Vantia a um campo do outro sistema.")
    obrigatorio = "razaoSocial" if destino == "LEADS" else None
    if obrigatorio and obrigatorio not in mapa:
        raise invalido("Ligue o campo \"Empresa / razão social\": sem ele o lead não é criado.")
    if destino == "CONTATOS" and not {"nome", "telefone", "celular"} & mapa.keys():
        raise invalido("Ligue o nome, o telefone ou o celular: sem um deles o contato não é criado.")
    # Criar etapas só faz sentido para oportunidades (lead não tem etapa).
    return {"d": destino, "c": caminho, "l": lista_em, "m": json.dumps(mapa, ensure_ascii=False), "au": bool(d.get("automatica")),
            "ce": destino == "OPORTUNIDADES" and bool(d.get("criar_etapas"))}


def _busca(bid: int):
    b = db().execute(text("select * from conexao_buscas where id = :i"), {"i": bid}).mappings().first()
    if b is None:
        raise NegocioException.nao_encontrado("Busca")
    return b


def criar_busca(cid: int, d: dict) -> dict:
    _uma(cid)
    v = _validar_busca(d)
    if db().execute(text("select count(*) from conexao_buscas where conexao_id = :i"), {"i": cid}).scalar_one() >= MAX_BUSCAS:
        raise NegocioException(409, f"Limite de {MAX_BUSCAS} buscas por conexão.")
    bid = db().execute(text(
        "insert into conexao_buscas (empresa_id, conexao_id, destino, caminho, lista_em, mapa, automatica, criar_etapas, criado_em) "
        "values (:e, :i, :d, :c, :l, cast(:m as jsonb), :au, :ce, :em) returning id"),
        {**v, "e": eu().empresa_id, "i": cid, "em": agora()}).scalar_one()
    return _dto_busca(_busca(bid))


def atualizar_busca(bid: int, d: dict) -> dict:
    _busca(bid)
    v = _validar_busca(d)
    db().execute(text("update conexao_buscas set destino = :d, caminho = :c, lista_em = :l, mapa = cast(:m as jsonb), "
                      "automatica = :au, criar_etapas = :ce where id = :i"), {**v, "i": bid})
    return _dto_busca(_busca(bid))


def excluir_busca(bid: int) -> None:
    _busca(bid)
    db().execute(text("delete from conexao_buscas where id = :i"), {"i": bid})


def _converter(lista: list, mapa: dict, modelo) -> list:
    """Cada registro de lá vira uma entrada do Vantia, pelo mapa. O que não é objeto vira item vazio (erro na linha)."""
    entradas = []
    for item in lista:
        if not isinstance(item, dict):
            entradas.append(None)
            continue
        entradas.append(modelo.model_validate({campo: _como_texto(no_caminho(item, origem)) for campo, origem in mapa.items()}))
    return entradas


def rodar(bid: int) -> dict:
    """Busca agora e grava. Devolve o resumo (e os primeiros erros, para a tela mostrar)."""
    b = _busca(bid)
    c = _uma(b["conexao_id"])
    destino = DESTINOS[b["destino"]]
    try:
        if not c["ativo"]:
            raise invalido("A conexão está desligada.")
        lista = _buscar_lista(c, b["caminho"], b["lista_em"])
        cortados = max(0, len(lista) - MAX_REGISTROS)
        lista = lista[:MAX_REGISTROS]
        if not lista:
            resumo = {"recebidos": 0, "criados": 0, "atualizados": 0, "erros": 0, "itens": []}
        else:
            mais = {"criar_etapas": True} if b["criar_etapas"] and b["destino"] == "OPORTUNIDADES" else {}
            resumo = destino["gravar"](_converter(lista, b["mapa"], destino["modelo"]), [], 1, **mais)
    except NegocioException as e:
        _anotar(bid, False, e.mensagem)
        return {"ok": False, "erro": e.mensagem}
    texto_ = (f"{resumo['recebidos']} recebido(s): {resumo['criados']} novo(s), {resumo['atualizados']} atualizado(s), "
              f"{resumo['erros']} com erro") + (f" ({cortados} além do limite de {MAX_REGISTROS} ficaram de fora)" if cortados else "")
    _anotar(bid, True, texto_)
    erros = [{"linha": i["linha"], "codigoExterno": i["codigoExterno"], "erro": i["erro"]} for i in resumo["itens"] if i["erro"]][:20]
    return {"ok": True, "mensagem": texto_, "recebidos": resumo["recebidos"], "criados": resumo["criados"],
            "atualizados": resumo["atualizados"], "erros": resumo["erros"], "primeirosErros": erros}


def _anotar(bid: int, ok: bool, resultado: str) -> None:
    db().execute(text("update conexao_buscas set ultima_em = :a, ultimo_ok = :o, ultimo_resultado = :r where id = :i"),
                 {"a": agora(), "o": ok, "r": resultado[:300], "i": bid})


# ---------------------------------------------------------------- rotina do trabalhador


def rodar_automaticas() -> None:
    """De hora em hora: roda as buscas marcadas como automáticas, em nome de quem criou a conexão.

    A busca grava com poder de administrador, então só roda ENQUANTO quem criou a conexão for administrador
    ativo (a mesma regra da chave de API). Se ele foi rebaixado ou desativado, a busca não roda e o motivo
    fica no resultado dela (a tela mostra): outro administrador precisa recriar a conexão.
    """
    with como_sistema() as s:
        pendentes = list(s.execute(text(
            "select b.id, b.empresa_id, u.id as uid, u.papel, u.ativo as usuario_ativo, u.nome, u.email from conexao_buscas b "
            "join conexoes c on c.id = b.conexao_id join usuarios u on u.id = c.criado_por_id "
            "join empresas e on e.id = b.empresa_id "
            "where b.automatica and c.ativo and e.ativa order by b.id")).mappings())
    for p in pendentes:
        if not p["usuario_ativo"] or p["papel"] != acesso.ADMIN:
            motivo = (f"Não rodou: {p['nome']}, que criou esta conexão, "
                      + ("foi desativado" if not p["usuario_ativo"] else "não é mais administrador")
                      + ". Um administrador precisa excluir a conexão e criar de novo.")
            try:
                with como_empresa(p["empresa_id"]):
                    _anotar(p["id"], False, motivo)
            except Exception:  # noqa: BLE001
                log.exception("Busca %s (empresa %s): não deu para anotar o motivo", p["id"], p["empresa_id"])
            log.info("Busca %s (empresa %s) não rodou: quem criou a conexão não é mais administrador ativo", p["id"], p["empresa_id"])
            continue
        quem = UsuarioLogado(id=p["uid"], empresa_id=p["empresa_id"], papel=acesso.ADMIN, nome=p["nome"], email=p["email"],
                             integracao=True)
        marca = acesso._usuario.set(quem)
        try:
            with como_empresa(p["empresa_id"]):
                r = rodar(p["id"])
            if not r["ok"]:
                log.info("Busca %s (empresa %s) não rodou: %s", p["id"], p["empresa_id"], r["erro"])
        except Exception:  # noqa: BLE001  uma busca com problema não segura as outras
            log.exception("Busca %s (empresa %s) falhou", p["id"], p["empresa_id"])
        finally:
            acesso._usuario.reset(marca)
