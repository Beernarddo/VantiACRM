"""Console Vantia: contas dos clientes (todas as empresas). Criar conta já no plano certo (em teste grátis
ou pagante), liberar módulos extras, limitar usuários, suspender, entrar como suporte, e acompanhar a
carteira: receita mensal, saúde/uso de cada conta, implantação e histórico do que a Vantia fez.

As funções chamadas pelas rotas rodam na transação SISTEMA da rota do Console (enxergam todas as
empresas): toda consulta de UMA conta filtra por empresa_id à mão. `verificar_testes` é a rotina de
hora em hora e abre as próprias transações.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import text

from vantia.config import config
from vantia.modelos import Segmento
from vantia.modulos.auditoria import servico as auditoria
from vantia.modulos.auth import servico as auth
from vantia.modulos.comum import email as correio
from vantia.modulos.console import auditoria as auditoria_console
from vantia.modulos.console import saude
from vantia.modulos.plano import servico as planos
from vantia.modulos.plano.modulo import Modulo
from vantia.nucleo.acesso import operador
from vantia.nucleo.comum import Req, agora, hoje
from vantia.nucleo.db import como_sistema, db
from vantia.nucleo.erros import NegocioException, invalido

log = logging.getLogger("vantia.console")

# Motivo gravado quando o teste acaba: é assim que se sabe que a suspensão foi do teste.
MOTIVO_TESTE = "O período de teste grátis terminou"


class NovaConta(Req):
    """teste_dias > 0 = começa em teste grátis; vazio/0 = já é cliente pagante."""

    empresa: str | None = None
    segmento: str | None = None
    plano_id: int | None = None
    nome: str | None = None
    email: str | None = None
    teste_dias: int | None = None


class EditarConta(Req):
    """Plano, extras, limite próprio (None = o do plano), valor combinado (None = tabela) e a anotação interna."""

    plano_id: int | None = None
    extras: list[str] | None = None
    max_usuarios: int | None = None
    observacao: str | None = None
    valor_combinado: Decimal | None = None


class Suspender(Req):
    suspender: bool = False
    motivo: str | None = None


class Teste(Req):
    dias: int | None = None


class Converter(Req):
    valor_combinado: Decimal | None = None


# ---------------------------------------------------------------- leitura


def resumo(q: str | None, situacao: str | None) -> dict:
    todas = _contas()
    f = "" if q is None else q.strip().lower()
    dig = re.sub(r"\D", "", f)

    def na_busca(c: dict) -> bool:
        return (not f or f in c["nome"].lower() or (bool(dig) and c["documento"] is not None and dig in c["documento"])
                or (c["adminEmail"] is not None and f in c["adminEmail"].lower()))

    def na_situacao(c: dict) -> bool:
        if situacao is None or not situacao.strip():
            return True
        if situacao == "teste":
            return c["ativa"] and _em_teste(c)
        if situacao == "pagantes":
            return c["ativa"] and not _em_teste(c)
        if situacao == "risco":
            return c["saude"]["nivel"] in (saude.RISCO, saude.ATENCAO)
        if situacao == "suspensas":
            return not c["ativa"]
        return True

    semana, mes = agora() - dt.timedelta(days=7), agora() - dt.timedelta(days=30)
    return {"contas": len(todas), "ativas": sum(1 for c in todas if c["ativa"]),
            "suspensas": sum(1 for c in todas if not c["ativa"]),
            "ativas7dias": sum(1 for c in todas if c["ultimoAcesso"] is not None and c["ultimoAcesso"] > semana),
            "novas30dias": sum(1 for c in todas if c["criadoEm"] > mes),
            "emTeste": sum(1 for c in todas if c["ativa"] and _em_teste(c)),
            "emRisco": sum(1 for c in todas if c["saude"]["nivel"] == saude.RISCO),
            "lista": [c for c in todas if na_busca(c) and na_situacao(c)]}


def conta(id_: int) -> dict:
    for c in _contas():
        if c["id"] == id_:
            return c
    raise NegocioException.nao_encontrado("Conta")


def painel() -> dict:
    """Visão da carteira. receitaMensal = soma das contas pagantes ativas; receitaEmTeste = quanto entra se
    os testes atuais virarem clientes. semPreco = contas pagantes sem preço definido (plano sem valor)."""
    todas = _contas()
    semana, mes = agora() - dt.timedelta(days=7), agora() - dt.timedelta(days=30)
    ativas = [c for c in todas if c["ativa"]]
    pagantes = [c for c in ativas if not _em_teste(c)]
    testes = sorted((c for c in ativas if _em_teste(c)), key=lambda c: c["testeAte"])
    receita = _soma(pagantes)
    com_valor = sum(1 for c in pagantes if c["valorMensal"] is not None and c["valorMensal"] > 0)
    por_plano: dict[str, list[dict]] = {}
    for c in pagantes:
        por_plano.setdefault("Sem plano" if c["plano"] is None else c["plano"], []).append(c)
    # Maior receita primeiro; empate fica em ordem alfabética (a ordenação é estável).
    receita_plano = sorted(({"plano": k, "contas": len(por_plano[k]), "receita": _soma(por_plano[k])} for k in sorted(por_plano)),
                           key=lambda x: x["receita"], reverse=True)
    return {"ativas": len(ativas), "pagantes": len(pagantes), "emTeste": len(testes), "suspensas": len(todas) - len(ativas),
            "receitaMensal": receita, "receitaEmTeste": _soma(testes),
            "ticketMedio": Decimal(0) if com_valor == 0 else (receita / com_valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            "novas30dias": sum(1 for c in todas if c["criadoEm"] > mes),
            "convertidas30dias": _contar_auditoria("VANTIA_CONVERSAO", mes),
            "testesEncerrados30dias": _contar_auditoria("VANTIA_TESTE_FIM", mes),
            "semPreco": len(pagantes) - com_valor,
            "usaram7dias": sum(1 for c in ativas if c["ultimoAcesso"] is not None and c["ultimoAcesso"] > semana),
            "testesAcabando": testes[:10],
            "emRisco": [c for c in ativas if c["saude"]["nivel"] == saude.RISCO][:20],
            "atencao": [c for c in ativas if c["saude"]["nivel"] == saude.ATENCAO][:20],
            "porPlano": receita_plano}


def historico(id_: int) -> list[dict]:
    """Linha do tempo da conta: o que a Vantia fez (plano, teste, suspensão, suporte) e a criação."""
    conta(id_)
    linhas = db().execute(text(
        "select em, acao, usuario_nome, detalhe from auditoria "
        "where empresa_id = :e and (acao like 'VANTIA%' or acao = 'CONTA_CRIADA') "
        "order by em desc, id desc limit 200"), {"e": id_}).mappings().all()
    return [{"em": x["em"], "acao": x["acao"], "acaoNome": auditoria.ACOES.get(x["acao"], x["acao"]),
             "quem": x["usuario_nome"], "detalhe": x["detalhe"]} for x in linhas]


def _contas() -> list[dict]:
    preco_modulo = planos.precos_modulos()
    linhas = db().execute(text("""
        select e.*, p.nome as plano_nome, p.preco_mensal as plano_preco,
          (select count(*) from usuarios u where u.empresa_id = e.id and u.ativo = true) as n_usuarios,
          (select count(*) from oportunidades o where o.empresa_id = e.id) as n_ops,
          (select max(u.ultimo_acesso) from usuarios u where u.empresa_id = e.id) as ultimo,
          (select u.nome from usuarios u where u.empresa_id = e.id and u.papel = 'ADMIN' order by u.id limit 1) as admin_nome,
          (select u.email from usuarios u where u.empresa_id = e.id and u.papel = 'ADMIN' order by u.id limit 1) as admin_email
        from empresas e left join planos p on p.id = e.plano_id
        order by e.criado_em desc""")).mappings().all()
    liberados = {x["id"]: planos.liberado(x["id"]) for x in linhas}
    saudes = saude.calcular([saude.Base(x["id"], x["ativa"], x["criado_em"], x["ultimo"], liberados[x["id"]].modulos,
                                        liberados[x["id"]].max_usuarios, x["teste_ate"]) for x in linhas])
    r = []
    for x in linhas:
        lib = liberados[x["id"]]
        seg = Segmento.de(x["segmento"])
        # Preço de tabela = plano + cada extra que tem preço (None = nada disso tem preço definido).
        tabela = x["plano_preco"]
        for k in lib.extras:
            p = preco_modulo.get(k)
            if p is not None:
                tabela = p if tabela is None else tabela + p
        combinado = x["valor_combinado"]
        r.append({"id": x["id"], "nome": x["nome"], "documento": x["documento"],
                  "segmento": None if seg is None else seg.name, "segmentoNome": None if seg is None else seg.nome,
                  "planoId": x["plano_id"], "plano": x["plano_nome"], "extras": list(lib.extras), "maxUsuarios": x["max_usuarios"],
                  "modulos": list(lib.modulos), "limiteUsuarios": lib.max_usuarios, "observacao": x["observacao_vantia"],
                  "ativa": x["ativa"], "bloqueioMotivo": x["bloqueio_motivo"], "criadoEm": x["criado_em"],
                  "usuarios": x["n_usuarios"], "oportunidades": x["n_ops"], "ultimoAcesso": x["ultimo"],
                  "admin": x["admin_nome"], "adminEmail": x["admin_email"], "testeAte": x["teste_ate"],
                  "pagoDesde": x["pago_desde"], "valorCombinado": combinado, "valorTabela": tabela,
                  "valorMensal": combinado if combinado is not None else tabela, "saude": saudes[x["id"]]})
    return r


# ---------------------------------------------------------------- alterações


def criar(r: NovaConta) -> dict:
    if _vazio(r.empresa) or _vazio(r.nome) or _vazio(r.email) or "@" not in r.email:
        raise invalido("Informe empresa, nome e e-mail do administrador.")
    if len(r.empresa) > 160 or len(r.nome) > 120 or len(r.email) > 160:
        raise invalido("Algum campo está longo demais.")
    dias = r.teste_dias or 0
    if dias < 0 or dias > 90:
        raise invalido("Teste grátis: de 1 a 90 dias.")
    plano = r.plano_id if r.plano_id is not None else planos.plano_padrao()
    c = auth.criar_conta_cliente(r.empresa, r.nome, r.email, r.segmento, plano)
    empresa_id = c["empresaId"]
    if dias > 0:
        ate = hoje() + dt.timedelta(days=dias)
        db().execute(text("update empresas set teste_ate = :d, pago_desde = null where id = :i"), {"d": ate, "i": empresa_id})
        _registrar(empresa_id, "CONTA_CRIADA", f"Conta criada pela Vantia, em teste grátis até {ate:%d/%m/%Y}")
    else:
        db().execute(text("update empresas set pago_desde = :d where id = :i"), {"d": hoje(), "i": empresa_id})
        _registrar(empresa_id, "CONTA_CRIADA", "Conta criada pela Vantia, já como cliente pagante")
    planos.esquecer(empresa_id)
    return c


def editar(id_: int, r: EditarConta) -> None:
    antes = conta(id_)
    valor = planos.preco(r.valor_combinado)
    planos.definir_conta(id_, r.plano_id, r.extras, r.max_usuarios)
    db().execute(text("update empresas set observacao_vantia = :o, valor_combinado = :v where id = :i"),
                 {"o": _corta(r.observacao, 1000), "v": valor, "i": id_})
    depois = conta(id_)
    mudou = []
    if antes["planoId"] != depois["planoId"]:
        mudou.append(f"plano {_nada(antes['plano'])} → {_nada(depois['plano'])}")
    entrou = sorted(set(depois["extras"]) - set(antes["extras"]))
    saiu = sorted(set(antes["extras"]) - set(depois["extras"]))
    if entrou:
        mudou.append("extras + " + _nomes(entrou))
    if saiu:
        mudou.append("extras − " + _nomes(saiu))
    if antes["maxUsuarios"] != depois["maxUsuarios"]:
        de = "do plano" if antes["maxUsuarios"] is None else antes["maxUsuarios"]
        para = "do plano" if depois["maxUsuarios"] is None else depois["maxUsuarios"]
        mudou.append(f"limite de usuários {de} → {para}")
    if antes["valorCombinado"] != valor:
        de = "tabela" if antes["valorCombinado"] is None else reais(antes["valorCombinado"])
        mudou.append(f"valor combinado {de} → {'tabela' if valor is None else reais(valor)}")
    if antes["observacao"] != depois["observacao"]:
        mudou.append("anotação interna")
    if mudou:
        d = "; ".join(mudou)
        _registrar(id_, "VANTIA_CONTA", d[0].upper() + d[1:])


def suspender(id_: int, r: Suspender) -> None:
    conta(id_)
    if r.suspender and _vazio(r.motivo):
        raise invalido("Diga o motivo (o cliente vê ao ser desconectado e recebe por e-mail ao tentar entrar).")
    db().execute(text("update empresas set ativa = :a, bloqueio_motivo = :m where id = :i"),
                 {"a": not r.suspender, "m": _corta(r.motivo.strip(), 200) if r.suspender else None, "i": id_})
    _registrar(id_, "VANTIA_CONTA", "Conta suspensa: " + r.motivo.strip() if r.suspender else "Conta reativada")


def estender_teste(id_: int, r: Teste | None) -> None:
    """Dá (ou estende) o teste grátis: termina daqui a {dias}. Conta parada pelo fim do teste volta a funcionar."""
    c = conta(id_)
    dias = 0 if r is None or r.dias is None else r.dias
    if dias < 1 or dias > 90:
        raise invalido("Teste grátis: de 1 a 90 dias.")
    parada_pelo_teste = not c["ativa"] and c["bloqueioMotivo"] == MOTIVO_TESTE
    if not _em_teste(c) and not parada_pelo_teste:
        raise invalido("Esta conta já é cliente pagante.")
    ate = hoje() + dt.timedelta(days=dias)
    db().execute(text("update empresas set teste_ate = :d, teste_avisado_em = null, pago_desde = null where id = :i"),
                 {"d": ate, "i": id_})
    if parada_pelo_teste:
        db().execute(text("update empresas set ativa = true, bloqueio_motivo = null where id = :i"), {"i": id_})
    planos.esquecer(id_)
    _registrar(id_, "VANTIA_TESTE", ("Teste reaberto" if parada_pelo_teste else "Teste estendido") + f" até {ate:%d/%m/%Y}")


def converter(id_: int, r: Converter | None) -> None:
    """O cliente fechou: sai do teste e vira pagante (com valor combinado, se houver)."""
    c = conta(id_)
    parada_pelo_teste = not c["ativa"] and c["bloqueioMotivo"] == MOTIVO_TESTE
    if not _em_teste(c) and not parada_pelo_teste:
        raise invalido("Esta conta já é cliente pagante.")
    valor = planos.preco(None if r is None else r.valor_combinado)
    db().execute(text("update empresas set teste_ate = null, teste_avisado_em = null, pago_desde = :d where id = :i"),
                 {"d": hoje(), "i": id_})
    if valor is not None:
        db().execute(text("update empresas set valor_combinado = :v where id = :i"), {"v": valor, "i": id_})
    if parada_pelo_teste:
        db().execute(text("update empresas set ativa = true, bloqueio_motivo = null where id = :i"), {"i": id_})
    planos.esquecer(id_)
    d = conta(id_)
    _registrar(id_, "VANTIA_CONVERSAO", "Plano " + _nada(d["plano"])
               + (f", {reais(d['valorMensal'])}/mês" if d["valorMensal"] is not None else ""))


def entrar_como(id_: int) -> dict:
    """Sessão de suporte (1 hora) como o administrador da conta, para configurar de longe.
    Devolve o token e o endereço do CRM que abre com ele."""
    conta(id_)
    op = operador()
    token = auth.entrar_como_suporte(id_, op.id, op.nome)["token"]
    auditoria_console.anotar("SUPORTE", _alvo(id_), "Sessão de suporte de 1 hora")
    return {"token": token, "url": config().url_publica.rstrip("/") + "/#/suporte/" + token}


# ---------------------------------------------------------------- teste grátis: aviso e fim automáticos


def verificar_testes() -> None:
    """De hora em hora: avisa por e-mail o administrador da conta 3 dias antes do teste acabar e suspende
    a conta quando o teste passa da data (a Vantia reabre ou converte pelo Console).

    Cada conta é tratada numa transação própria: um e-mail recusado não desfaz o que já foi feito nas outras.
    """
    dia = hoje()
    with como_sistema() as s:
        vencidas = s.execute(text(
            "select id, nome from empresas where ativa = true and teste_ate is not null and teste_ate < :h"), {"h": dia}).all()
    for id_, nome in vencidas:
        with como_sistema() as s:
            s.execute(text("update empresas set ativa = false, bloqueio_motivo = :m where id = :i"), {"m": MOTIVO_TESTE, "i": id_})
            auditoria.registrar(id_, None, "Vantia (automático)", "VANTIA_TESTE_FIM",
                                "Teste grátis acabou: conta suspensa até a Vantia converter ou reabrir")
        planos.esquecer(id_)
        log.info("Teste grátis da conta %s (%s) acabou: conta suspensa.", id_, nome)

    with como_sistema() as s:
        avisar = s.execute(text(
            "select id, nome, teste_ate from empresas "
            "where ativa = true and teste_ate is not null and teste_avisado_em is null and teste_ate <= :d"),
            {"d": dia + dt.timedelta(days=3)}).all()
    url = config().url_publica.rstrip("/")
    for id_, nome, ate in avisar:
        with como_sistema() as s:
            admins = s.execute(text(
                "select nome, email from usuarios where empresa_id = :e and papel = 'ADMIN' and ativo = true"), {"e": id_}).all()
            for nome_admin, email_admin in admins:
                correio.enviar(correio.Email(
                    email_admin, f"Vantia CRM: seu teste grátis termina em {ate:%d/%m/%Y}",
                    f"Olá, {str(nome_admin).split(' ')[0]}.\n\nO teste grátis do Vantia CRM da {nome} termina em {ate:%d/%m/%Y}"
                    ". Depois dessa data a equipe deixa de conseguir entrar.\n\n"
                    "Para continuar usando (e manter tudo o que já foi cadastrado), fale com a Vantia Tech.\n\n"
                    f"Acesse: {url}", None, "Vantia CRM"))
            s.execute(text("update empresas set teste_avisado_em = :a where id = :i"), {"a": agora(), "i": id_})
            auditoria.registrar(id_, None, "Vantia (automático)", "VANTIA_TESTE", "Aviso de fim do teste enviado ao administrador")


# ---------------------------------------------------------------- apoio


def _em_teste(c: dict) -> bool:
    return c["testeAte"] is not None


def _contar_auditoria(acao: str, desde: dt.datetime) -> int:
    return db().execute(text("select count(*) from auditoria where acao = :a and em >= :d"), {"a": acao, "d": desde}).scalar_one()


_NA_AUDITORIA_DO_CONSOLE = {"CONTA_CRIADA": "CONTA_CRIADA", "VANTIA_CONTA": "CONTA_ALTERADA", "VANTIA_TESTE": "TESTE_ESTENDIDO",
                            "VANTIA_CONVERSAO": "CONTA_CONVERTIDA", "VANTIA_ACESSO": "SUPORTE"}


def _alvo(empresa_id: int) -> str:
    nome = db().execute(text("select nome from empresas where id = :i"), {"i": empresa_id}).scalar()
    return f"Conta {empresa_id}: {nome}"


def _registrar(empresa_id: int, acao: str, detalhe: str) -> None:
    """Fica nos dois lugares: no histórico da conta (auditoria da empresa, que o cliente vê) e na
    auditoria do Console (quem da Vantia fez, de qual IP)."""
    auditoria.registrar(empresa_id, None, f"{operador().nome} (Vantia Tech)", acao, detalhe)
    no_console = _NA_AUDITORIA_DO_CONSOLE.get(acao, acao)
    if acao == "VANTIA_CONTA" and detalhe.startswith("Conta suspensa"):
        no_console = "CONTA_SUSPENSA"
    elif acao == "VANTIA_CONTA" and detalhe.startswith("Conta reativada"):
        no_console = "CONTA_REATIVADA"
    auditoria_console.anotar(no_console, _alvo(empresa_id), detalhe)


def _soma(lista: list[dict]) -> Decimal:
    return sum((c["valorMensal"] for c in lista if c["valorMensal"] is not None), Decimal(0))


def _nomes(chaves: list[str]) -> str:
    return ", ".join(m.nome if (m := Modulo.da_chave(k)) is not None else k for k in chaves)


def reais(v: Decimal) -> str:
    """R$ 1.234,56 (o histórico é texto pronto, no formato brasileiro)."""
    return "R$ " + f"{v:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")


def _nada(s: str | None) -> str:
    return "sem plano" if s is None else s


def _vazio(s: str | None) -> bool:
    return s is None or not s.strip()


def _corta(s: str | None, maximo: int) -> str | None:
    if _vazio(s):
        return None
    return s.strip()[:maximo]
