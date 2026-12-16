"""Empresa (dados, descontos, personalização e modelo), funil, motivos de perda e campos
personalizados. (Porte de PersonalizacaoTest, CamposTest e das partes de funil e motivos de
PlaybookEPrioridadesTest e IsolamentoEntreEmpresasTest que não dependem de outros módulos.)"""
import uuid

import pytest
from sqlalchemy import text

from conftest import SENHA
from vantia.modelos import CampoPersonalizadoEntidade, Oportunidade
from vantia.modulos.campo import servico as campos
from vantia.modulos.comum.extras import extras_ler
from vantia.nucleo.db import transacao
from vantia.nucleo.erros import NegocioException


def _nomes(lista) -> list[str]:
    return [x["nome"] for x in lista]


def _oportunidade(conta, etapa_id: int) -> None:
    """Uma oportunidade gravada direto no banco (o módulo de oportunidades é de outra leva)."""
    with transacao(conta.empresa_id) as s:
        s.add(Oportunidade(titulo="Projeto X", etapa_id=etapa_id, responsavel_id=conta.usuario_id))


# ---------------------------------------------------------------- empresa


def test_empresa_so_ve_e_altera_os_proprios_dados(nova_conta):
    a, b = nova_conta("Empresa A"), nova_conta("Empresa B")
    r = a.put("/api/empresa", {"nome": " A Renomeada ", "documento": "12.345.678/0001-90"})
    assert r.status_code == 200 and r.json()["documento"] == "12345678000190"
    assert a.get("/api/empresa").json()["nome"] == "A Renomeada"
    assert b.get("/api/empresa").json()["nome"] == "Empresa B"
    assert b.get("/api/empresa").json()["documento"] is None
    assert a.put("/api/empresa", {"documento": "abc"}).json() == {"erro": "CNPJ inválido."}
    assert a.put("/api/empresa", {"nome": "x" * 161}).json() == {"erro": "Nome muito longo."}
    assert a.put("/api/empresa", {"documento": ""}).json()["documento"] is None
    # Nome no topo do sistema: o administrador escreve o dele; vazio volta ao padrão ("Vantia CRM").
    assert a.put("/api/empresa", {"marca": " Fibra Vendas "}).json()["marca"] == "Fibra Vendas"
    assert a.get("/api/empresa").json()["nome"] == "A Renomeada" and b.get("/api/empresa").json()["marca"] is None
    assert a.put("/api/empresa", {"marca": "m" * 41}).json() == {"erro": "Nome da marca muito longo (até 40 letras)."}
    assert a.put("/api/empresa", {"marca": ""}).json()["marca"] is None
    assert set(a.get("/api/empresa").json()) == {"id", "nome", "documento", "marca", "segmento", "personalizacao", "plano",
                                                  "modulos", "maxUsuarios", "usuariosAtivos", "testeAte"}


def test_limites_de_desconto(conta):
    v = conta.novo_usuario("VENDEDOR")
    assert conta.get("/api/empresa/descontos").json() == {"vendedor": None, "gestor": None}
    assert v.put("/api/empresa/descontos", {"vendedor": 50}).status_code == 403
    r = conta.put("/api/empresa/descontos", {"vendedor": 101})
    assert r.status_code == 400 and r.json()["erro"] == "Desconto máximo vai de 0 a 100%."
    assert conta.put("/api/empresa/descontos", {"vendedor": 5.5, "gestor": 20}).json() == {"vendedor": 5.5, "gestor": 20}
    assert v.get("/api/empresa/descontos").json() == {"vendedor": 5.5, "gestor": 20}
    aud = conta.suporte().get("/api/auditoria?acao=CONFIGURACAO").json()["itens"]
    assert aud[0]["detalhe"] == "Limites de desconto: vendedor 5.5%, gestor 20%"


def test_cadastro_com_modelo_de_ecommerce(cliente, conta):
    segmentos = cliente.get("/api/publico/segmentos").json()
    assert len(segmentos) == 4
    assert set(segmentos[0]) == {"codigo", "nome", "descricao", "etapas"}
    r = cliente.post("/api/publico/cadastro", json={"empresa": "X", "nome": "Y Z", "email": f"x-{uuid.uuid4()}@teste.com",
                                                    "senha": SENHA, "segmento": "PADARIA"})
    assert r.status_code == 400

    t = cliente.post("/api/publico/cadastro", json={"empresa": "Loja", "nome": "Dona Loja", "email": f"loja-{uuid.uuid4()}@teste.com",
                                                    "senha": SENHA, "segmento": "ecommerce"}).json()["token"]
    h = {"Authorization": f"Bearer {t}"}
    empresa = cliente.get("/api/eu", headers=h).json()["empresa"]
    assert empresa["segmento"] == "ECOMMERCE"
    p = empresa["personalizacao"]
    assert "relacionamento" in p["modulosDesligados"]
    assert p["campos"]["mensalidade"]["visivel"] is False
    assert p["campos"]["tipo"]["rotulo"] == "Canal"
    assert "WhatsApp" in p["tipos"]
    assert _nomes(cliente.get("/api/funil/etapas", headers=h).json()) == ["Novo contato", "Orçamento enviado", "Negociação", "Aguardando pagamento"]
    assert "Frete caro" in _nomes(cliente.get("/api/motivos-perda", headers=h).json())

    # Conta sem segmento continua como antes (Assinatura).
    pa = conta.eu["empresa"]["personalizacao"]
    assert conta.eu["empresa"]["segmento"] == "ASSINATURA"
    assert pa["modulosDesligados"] == [] and pa["campos"]["mensalidade"]["visivel"] is True
    assert _nomes(conta.get("/api/funil/etapas").json()) == ["Prospecção", "Qualificação", "Proposta", "Negociação"]


def test_ajuste_fino_e_aplicar_modelo(conta):
    g = conta.novo_usuario("GESTOR")
    sup = conta.suporte()
    ajuste = {"modulosDesligados": ["agenda", "inexistente"],
              "campos": {"instalacao": {"visivel": True, "rotulo": "Frete"}, "valor": {"visivel": False, "rotulo": ""},
                         "produto": {"visivel": False, "rotulo": "Produto"}},
              "tipos": ["Site", " site ", "Balcão", ""]}
    assert g.put("/api/empresa/personalizacao", ajuste).status_code == 403
    assert conta.put("/api/empresa/personalizacao", ajuste).status_code == 403
    p = sup.put("/api/empresa/personalizacao", ajuste).json()["personalizacao"]
    assert p["modulosDesligados"] == ["agenda"]
    assert p["campos"]["instalacao"]["rotulo"] == "Frete"
    # Valor nunca some e volta ao nome original quando vazio.
    assert p["campos"]["valor"] == {"visivel": True, "rotulo": "Valor total"}
    assert p["campos"]["produto"]["visivel"] is False
    assert p["tipos"] == ["Site", "Balcão"]
    # O gestor lê a mesma personalização.
    assert "agenda" in g.get("/api/empresa/personalizacao").json()["modulosDesligados"]
    opcoes = g.get("/api/empresa/personalizacao/opcoes").json()
    assert opcoes["modulos"]["agenda"] == "Agenda" and opcoes["campos"]["valor"] == "Valor total" and len(opcoes["segmentos"]) == 4

    # Aplicar modelo sem oportunidades: troca funil e motivos.
    assert sup.post("/api/empresa/segmento", {"segmento": "SERVICOS", "trocarFunil": True}).status_code == 200
    etapas = conta.get("/api/funil/etapas").json()
    assert _nomes(etapas) == ["Diagnóstico", "Proposta", "Negociação", "Contrato"]
    motivos = _nomes(conta.get("/api/motivos-perda").json())
    assert "Projeto adiado" in motivos and "Não era o momento" not in motivos
    # O motivo que saiu do modelo fica guardado, inativo, e o que já existia é reaproveitado.
    todos = conta.get("/api/motivos-perda?inativos=true").json()
    assert next(m for m in todos if m["nome"] == "Não era o momento")["ativo"] is False
    assert _nomes(todos).count("Preço") == 1
    empresa = conta.get("/api/eu").json()["empresa"]
    assert empresa["segmento"] == "SERVICOS"
    assert empresa["personalizacao"]["campos"]["instalacao"]["rotulo"] == "Implantação"

    # Com oportunidade, o funil não é trocado (409), mas sem trocar funil o modelo aplica.
    _oportunidade(conta, etapas[0]["id"])
    r = sup.post("/api/empresa/segmento", {"segmento": "GENERICO", "trocarFunil": True})
    assert r.status_code == 409 and "1 oportunidade(s)" in r.json()["erro"]
    assert _nomes(conta.get("/api/funil/etapas").json()) == ["Diagnóstico", "Proposta", "Negociação", "Contrato"]
    assert sup.post("/api/empresa/segmento", {"segmento": "GENERICO", "trocarFunil": False}).status_code == 200
    assert conta.get("/api/eu").json()["empresa"]["personalizacao"]["campos"]["tipo"]["visivel"] is False
    r = sup.post("/api/empresa/segmento", {"segmento": "???"})
    assert r.status_code == 400 and r.json()["erro"] == "Escolha o tipo de negócio."
    assert g.post("/api/empresa/segmento", {"segmento": "GENERICO"}).status_code == 403
    detalhes = [i["detalhe"] for i in sup.get("/api/auditoria?acao=CONFIGURACAO").json()["itens"]]
    assert "Aplicou o modelo Serviços B2B (com funil)" in detalhes and "Personalização (menu e campos)" in detalhes


# ---------------------------------------------------------------- funil


def test_funil_admin_substitui_a_lista(conta):
    g, v = conta.novo_usuario("GESTOR"), conta.novo_usuario("VENDEDOR")
    etapas = v.get("/api/funil/etapas").json()
    assert [(e["nome"], e["ordem"], e["probabilidade"]) for e in etapas] == [
        ("Prospecção", 1, 10), ("Qualificação", 2, 25), ("Proposta", 3, 50), ("Negociação", 4, 75)]
    assert etapas[0]["camposObrigatorios"] == [] and etapas[0]["playbook"] is None and etapas[0]["diasEsfriar"] == 7
    assert g.put("/api/funil/etapas", []).status_code == 403

    for corpo, msg in [([], "O funil precisa de pelo menos uma etapa."),
                       ([{"nome": f"E{i}"} for i in range(21)], "O funil pode ter no máximo 20 etapas."),
                       ([{"nome": " "}], "Toda etapa precisa de nome."),
                       ([{"nome": "x" * 61}], "Nome de etapa muito longo."),
                       ([{"nome": "A", "probabilidade": 101}], "Probabilidade vai de 0 a 100."),
                       ([{"nome": "A"}, {"nome": " a "}], 'Há duas etapas chamadas "a".'),
                       ([{"id": 999999999, "nome": "A"}], "Etapa não encontrada. Recarregue a tela.")]:
        r = conta.put("/api/funil/etapas", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, r.text

    # Renomeia, reordena, cria e remove de uma vez.
    nova = conta.put("/api/funil/etapas", [{"id": etapas[2]["id"], "nome": "Proposta enviada", "probabilidade": 55},
                                             {"id": etapas[0]["id"], "nome": "Prospecção", "probabilidade": 10},
                                             {"nome": "Fechamento", "probabilidade": 90}]).json()
    assert [(e["nome"], e["ordem"], e["probabilidade"]) for e in nova] == [
        ("Proposta enviada", 1, 55), ("Prospecção", 2, 10), ("Fechamento", 3, 90)]
    assert nova[0]["id"] == etapas[2]["id"]

    # Etapa com oportunidade não sai do funil.
    _oportunidade(conta, nova[2]["id"])
    r = conta.put("/api/funil/etapas", [{"id": nova[0]["id"], "nome": "Proposta enviada", "probabilidade": 55}])
    assert r.status_code == 409 and 'A etapa "Fechamento" tem 1 oportunidade(s)' in r.json()["erro"]
    assert len(conta.get("/api/funil/etapas").json()) == 3


def test_regras_da_etapa_playbook_campos_obrigatorios_e_esfriar(conta):
    v, g = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    proposta = conta.get("/api/funil/etapas").json()[2]["id"]
    url = f"/api/funil/etapas/{proposta}/regras"
    campo = conta.suporte().post("/api/campos", {"entidade": "OPORTUNIDADE", "nome": "Data da visita", "tipo": "DATA"}).json()["id"]

    disponiveis = v.get("/api/funil/etapas/campos").json()
    assert disponiveis[:2] == [{"chave": "valor", "nome": "Valor"}, {"chave": "organizacao", "nome": "Empresa"}]
    assert disponiveis[-1] == {"chave": f"c{campo}", "nome": "Data da visita"} and len(disponiveis) == 7

    # Vendedor não configura; chave desconhecida é recusada.
    assert v.put(url, {"playbook": "x"}).status_code == 403
    r = conta.put(url, {"camposObrigatorios": ["xyz"]})
    assert r.status_code == 400 and r.json()["erro"] == "Campo desconhecido: xyz"
    assert conta.put(url, {"diasEsfriar": 0}).json()["erro"] == "Dias para esfriar: de 1 a 365."
    assert conta.put(url, {"playbook": "x" * 2001}).json()["erro"] == "Playbook muito longo (máximo 2000 caracteres)."
    assert conta.put("/api/funil/etapas/999999999/regras", {}).status_code == 404

    e = g.put(url, {"playbook": " Objetivo: apresentar a proposta. ", "diasEsfriar": 5,
                    "camposObrigatorios": ["valor", "organizacao", "valor", f"c{campo}"]}).json()
    assert e["camposObrigatorios"] == ["valor", "organizacao", f"c{campo}"] and e["diasEsfriar"] == 5
    assert v.get("/api/funil/etapas").json()[2]["playbook"] == "Objetivo: apresentar a proposta."
    # Sem nada no corpo, limpa as regras (inclusive o "esfriar").
    limpa = conta.put(url, {}).json()
    assert limpa["playbook"] is None and limpa["camposObrigatorios"] == [] and limpa["diasEsfriar"] is None


def test_funil_de_outra_empresa_nao_vale(nova_conta):
    a, b = nova_conta(), nova_conta()
    etapa_a = a.get("/api/funil/etapas").json()[0]
    assert b.put(f"/api/funil/etapas/{etapa_a['id']}/regras", {"playbook": "Hack"}).status_code == 404
    r = b.put("/api/funil/etapas", [{"id": etapa_a["id"], "nome": "Hack"}])
    assert r.status_code == 400 and r.json()["erro"] == "Etapa não encontrada. Recarregue a tela."
    assert a.get("/api/funil/etapas").json()[0] == etapa_a


# ---------------------------------------------------------------- motivos de perda


def test_motivos_de_perda_da_lista(nova_conta):
    conta, outra = nova_conta(), nova_conta()
    v, g = conta.novo_usuario("VENDEDOR"), conta.novo_usuario("GESTOR")
    iniciais = v.get("/api/motivos-perda").json()
    assert len(iniciais) == 6 and iniciais[0] == {"id": iniciais[0]["id"], "nome": "Preço", "ativo": True}
    assert v.put("/api/motivos-perda", []).status_code == 403
    r = conta.put("/api/motivos-perda", [{"nome": "Preço"}, {"nome": "preço"}])
    assert r.status_code == 400 and r.json()["erro"] == 'O motivo "preço" está repetido.'
    assert conta.put("/api/motivos-perda", [{"nome": ""}]).json()["erro"] == "Todo motivo precisa de nome."
    assert conta.put("/api/motivos-perda", [{"nome": f"M{i}"} for i in range(41)]).json()["erro"] == "No máximo 40 motivos."
    assert conta.put("/api/motivos-perda", [{"id": 999999999, "nome": "X"}]).json()["erro"] == "Motivo não encontrado. Recarregue a tela."

    # O gestor também edita. Quem some da lista vira inativo; a ordem é a da lista.
    lista = g.put("/api/motivos-perda", [{"nome": "Concorrente"}, {"id": iniciais[0]["id"], "nome": "Preço alto"}]).json()
    assert len(lista) == 7
    assert _nomes(v.get("/api/motivos-perda").json()) == ["Concorrente", "Preço alto"]
    assert sum(1 for m in v.get("/api/motivos-perda?inativos=true").json() if not m["ativo"]) == 5

    # Motivo de outra empresa não entra na lista, e a outra empresa segue com os dela.
    r = outra.put("/api/motivos-perda", [{"id": iniciais[0]["id"], "nome": "Hack"}])
    assert r.status_code == 400
    assert len(outra.get("/api/motivos-perda").json()) == 6


# ---------------------------------------------------------------- campos personalizados


def _campo(sup, entidade, nome, tipo, opcoes=None, obrigatorio=False) -> int:
    corpo = {"entidade": entidade, "nome": nome, "tipo": tipo, "obrigatorio": obrigatorio}
    if opcoes is not None:
        corpo["opcoes"] = opcoes
    r = sup.post("/api/campos", corpo)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_campos_personalizados_so_o_suporte_configura(conta):
    v, sup = conta.novo_usuario("VENDEDOR"), conta.suporte()
    velocidade = _campo(sup, "CLIENTE", "Velocidade", "LISTA", "100MB\r\n500MB\n\n1GB\n500MB", True)
    linhas = _campo(sup, "CLIENTE", "Nº de linhas", "NUMERO")
    _campo(sup, "OPORTUNIDADE", "Data da visita", "DATA")
    assert v.post("/api/campos", {"entidade": "LEAD", "nome": "x", "tipo": "TEXTO"}).status_code == 403
    assert conta.post("/api/campos", {"entidade": "LEAD", "nome": "x", "tipo": "TEXTO"}).status_code == 403
    for corpo, msg in [({"entidade": "LEAD", "nome": "Lista vazia", "tipo": "LISTA"}, "Campo de lista precisa de pelo menos uma opção (uma por linha)."),
                       ({"nome": "x", "tipo": "TEXTO"}, "Escolha onde o campo aparece."),
                       ({"entidade": "LEAD", "tipo": "TEXTO"}, "Dê um nome para o campo."),
                       ({"entidade": "LEAD", "nome": "x" * 61, "tipo": "TEXTO"}, "Nome muito longo."),
                       ({"entidade": "LEAD", "nome": "x"}, "Escolha o tipo do campo."),
                       ({"entidade": "FORNECEDOR", "nome": "x", "tipo": "TEXTO"}, "Dados inválidos.")]:
        r = sup.post("/api/campos", corpo)
        assert r.status_code == 400 and r.json() == {"erro": msg}, r.text

    do_cliente = v.get("/api/campos?entidade=CLIENTE").json()
    assert do_cliente == [
        {"id": velocidade, "entidade": "CLIENTE", "nome": "Velocidade", "tipo": "LISTA", "opcoes": ["100MB", "500MB", "1GB"],
         "obrigatorio": True, "ordem": 0},
        {"id": linhas, "entidade": "CLIENTE", "nome": "Nº de linhas", "tipo": "NUMERO", "opcoes": [], "obrigatorio": False, "ordem": 0}]
    assert len(v.get("/api/campos").json()) == 3
    assert v.get("/api/campos?entidade=FORNECEDOR").status_code == 400

    # O tipo não muda; nome, opções, obrigatório e ordem sim.
    r = sup.put(f"/api/campos/{linhas}", {"entidade": "CLIENTE", "nome": "Linhas", "tipo": "TEXTO"})
    assert r.status_code == 400 and r.json()["erro"] == "O tipo do campo não muda depois de criado. Crie outro campo."
    alterado = sup.put(f"/api/campos/{linhas}", {"entidade": "CLIENTE", "nome": " Linhas ", "tipo": "NUMERO", "obrigatorio": True, "ordem": -1}).json()
    assert alterado["nome"] == "Linhas" and alterado["obrigatorio"] is True and alterado["ordem"] == -1
    assert [c["id"] for c in v.get("/api/campos?entidade=CLIENTE").json()] == [linhas, velocidade]

    # Desativar o campo: some da lista.
    assert v.delete(f"/api/campos/{linhas}").status_code == 403
    r = sup.delete(f"/api/campos/{linhas}")
    assert r.status_code == 204 and r.content == b""
    assert len(v.get("/api/campos?entidade=CLIENTE").json()) == 1
    assert sup.delete("/api/campos/999999999").status_code == 404


def test_valores_dos_campos_sao_validados_e_misturados(conta):
    sup = conta.suporte()
    velocidade = str(_campo(sup, "CLIENTE", "Velocidade", "LISTA", "100MB\n500MB\n1GB", True))
    linhas = str(_campo(sup, "CLIENTE", "Nº de linhas", "NUMERO"))
    visita = str(_campo(sup, "CLIENTE", "Data da visita", "DATA"))
    vip = str(_campo(sup, "CLIENTE", "VIP", "SIM_NAO"))
    obs = str(_campo(sup, "CLIENTE", "Obs", "TEXTO"))
    cliente = CampoPersonalizadoEntidade.CLIENTE

    def aplicar(atual, valores):
        with transacao(conta.empresa_id):
            return campos.aplicar(cliente, atual, valores)

    def erro(valores) -> str:
        with pytest.raises(NegocioException) as e:
            aplicar(None, valores)
        assert e.value.status == 400
        return e.value.mensagem

    # Obrigatório, opção inválida e tipo errado.
    assert erro({}) == 'Preencha o campo "Velocidade".'
    assert erro({velocidade: "10GB"}) == 'Opção inválida em "Velocidade".'
    assert erro({velocidade: "1GB", linhas: "1.2.3,4,5"}) == '"Nº de linhas" precisa ser um número.'
    assert erro({velocidade: "1GB", visita: "amanhã"}) == '"Data da visita" precisa ser uma data.'
    assert erro({velocidade: "1GB", vip: "talvez"}) == '"VIP" é sim ou não.'

    gravado = aplicar(None, {velocidade: "500MB", linhas: "1.200", visita: "2026-12-20T10:00:00", vip: "Sim", obs: "  oi  "})
    assert extras_ler(gravado) == {velocidade: "500MB", linhas: 1200, visita: "2026-12-20", vip: True, obs: "oi"}
    assert extras_ler(aplicar(None, {velocidade: "1GB", linhas: "R$ 1.200,50", vip: False})) == {velocidade: "1GB", linhas: 1200.5, vip: False}
    assert extras_ler(aplicar(None, {velocidade: "1GB", linhas: 7}))[linhas] == 7
    # Texto longo é cortado em 500 caracteres.
    assert len(extras_ler(aplicar(None, {velocidade: "1GB", obs: "x" * 900}))[obs]) == 500

    # Sem "valores" (importação, integração) nada muda; valor vazio apaga só aquele campo.
    assert aplicar(gravado, None) == gravado
    assert extras_ler(aplicar(gravado, {velocidade: "1GB", linhas: "", vip: True})) == {velocidade: "1GB", vip: True}
    # Campo desativado some das telas, mas o valor gravado continua.
    sup.delete(f"/api/campos/{linhas}")
    assert extras_ler(aplicar(gravado, {velocidade: "1GB"})) == {velocidade: "1GB", linhas: 1200}
    assert campos.ler("{quebrado") == {} and campos.ler(None) == {}


def test_campos_de_outra_empresa_nao_valem(nova_conta):
    a, b = nova_conta(), nova_conta()
    campo_a = _campo(a.suporte(), "LEAD", "Segredo da A", "TEXTO")
    sup_b = b.suporte()
    assert sup_b.get("/api/campos").json() == []
    assert sup_b.put(f"/api/campos/{campo_a}", {"entidade": "LEAD", "nome": "Hack", "tipo": "TEXTO"}).status_code == 404
    assert sup_b.delete(f"/api/campos/{campo_a}").status_code == 404
    # Valor mandado para o campo da outra empresa é ignorado.
    with transacao(b.empresa_id):
        assert campos.aplicar(CampoPersonalizadoEntidade.LEAD, None, {str(campo_a): "valor"}) is None
    with transacao(b.empresa_id) as s:
        assert s.execute(text("select count(*) from campos_personalizados")).scalar_one() == 0


def test_excluir_etapa_leva_os_negocios_para_outra(conta):
    """Quadro estilo Trello: excluir uma coluna com negócios exige o destino e leva todos para lá."""
    g = conta.novo_usuario("GESTOR")
    etapas = conta.get("/api/funil/etapas").json()
    qualif, proposta = etapas[1]["id"], etapas[2]["id"]
    _oportunidade(conta, qualif)
    assert g.delete(f"/api/funil/etapas/{qualif}?moverPara={proposta}").status_code == 403
    r = conta.delete(f"/api/funil/etapas/{qualif}")
    assert r.status_code == 409 and "Escolha para qual etapa" in r.json()["mensagem"]
    r = conta.delete(f"/api/funil/etapas/{qualif}?moverPara={proposta}")
    assert r.status_code == 200, r.text
    assert [(e["nome"], e["ordem"]) for e in r.json()] == [("Prospecção", 1), ("Proposta", 2), ("Negociação", 3)]
    with transacao(conta.empresa_id) as s:
        assert s.execute(text("select count(*) from oportunidades where etapa_id = :e"), {"e": proposta}).scalar_one() == 1
        assert s.execute(text("select count(*) from oportunidade_historico where texto like '%saiu do funil%'")).scalar_one() == 1
    # Etapa vazia sai sem destino.
    assert conta.delete(f"/api/funil/etapas/{etapas[0]['id']}").status_code == 200
    assert conta.delete("/api/funil/etapas/999999999").status_code == 404
