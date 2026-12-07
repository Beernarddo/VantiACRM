"""Junção de cadastros duplicados. (Porte de AnexosEMesclarTest.mesclarDuplicados; o anexo é criado
pelo modelo, para não depender do módulo de anexos.)"""
from sqlalchemy import func, select

from apoio_clientes import criado, eventos, precisa_rota, rel
from vantia.modelos import Anexo, Lead
from vantia.nucleo.db import transacao


def test_mesclar_duplicados(conta, nova_conta):
    v = conta.novo_usuario("VENDEDOR")
    principal = criado(conta.post("/api/organizacoes", {"nome": "Padaria Sol", "observacoes": "Cliente antigo"}))
    dup = criado(conta.post("/api/organizacoes", {"nome": "Padaria do Sol", "documento": "11222333000144",
                                                  "telefone": "(11) 3333-4444", "observacoes": "Paga em dia"}))
    filial = criado(conta.post("/api/organizacoes", {"nome": "Padaria Sol Filial"}))
    conta.put(f"/api/organizacoes/{filial}/matriz", {"matrizId": dup})
    criado(conta.post("/api/contatos", {"nome": "Ana", "organizacaoId": dup}))
    conta.post(f"/api/organizacoes/{dup}/relacionamentos", rel("Telefone", "Ligou"))
    with transacao(conta.empresa_id) as s:
        s.add(Anexo(organizacao_id=dup, nome="contrato.pdf", tipo="application/pdf", conteudo=b"\x09", usuario_id=conta.usuario_id))
        s.add(Lead(razao_social="Lead da padaria", responsavel_id=conta.usuario_id, organizacao_id=dup))

    assert v.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": dup}).status_code == 403
    r = conta.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": principal})
    assert r.status_code == 400 and r.json() == {"erro": "Escolha outro cadastro para juntar a este."}
    assert conta.post(f"/api/organizacoes/{principal}/mesclar", {}).status_code == 400
    r = conta.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": dup})
    assert r.status_code == 200, r.text
    r = r.json()
    assert (r["contatos"], r["oportunidades"], r["atividades"], r["leads"], r["relacionamentos"], r["anexos"]) == (1, 0, 0, 1, 1, 1)
    assert r["organizacao"]["documento"] == "11222333000144" and r["organizacao"]["telefone"] == "(11) 3333-4444"
    assert r["organizacao"]["observacoes"] == "Cliente antigo\n\n[De Padaria do Sol] Paga em dia"
    assert r["organizacao"]["ultimoContato"] is not None

    assert conta.get(f"/api/organizacoes/{dup}").status_code == 404
    ficha = conta.get(f"/api/organizacoes/{principal}").json()
    assert len(ficha["contatos"]) == 1 and len(ficha["relacionamentos"]) == 1
    assert [f["id"] for f in ficha["filiais"]] == [filial]
    mesclagem = next(a for a in ficha["alteracoes"] if a["campo"] == "mesclagem")
    assert (mesclagem["antes"], mesclagem["depois"]) == ("Padaria do Sol (11222333000144)", "Padaria Sol")
    with transacao(conta.empresa_id) as s:
        assert s.execute(select(func.count()).select_from(Anexo).where(Anexo.organizacao_id == principal)).scalar_one() == 1
        assert s.execute(select(Lead.organizacao_id).where(Lead.razao_social == "Lead da padaria")).scalar_one() == principal
    tipos = [e[0] for e in eventos(conta, "organizacao.") if e[1]["id"] in (principal, dup)]
    assert tipos[-2:] == ["organizacao.excluida", "organizacao.atualizada"]

    # Outra empresa não consegue juntar cadastros da A.
    b = nova_conta()
    da_b = criado(b.post("/api/organizacoes", {"nome": "Da B"}))
    assert b.post(f"/api/organizacoes/{da_b}/mesclar", {"duplicadoId": principal}).status_code == 404
    assert b.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": da_b}).status_code == 404


def test_mesclar_leva_as_oportunidades(conta):
    precisa_rota(conta, "/api/oportunidades")
    principal = criado(conta.post("/api/organizacoes", {"nome": "Padaria Sol"}))
    dup = criado(conta.post("/api/organizacoes", {"nome": "Padaria do Sol"}))
    criado(conta.post("/api/oportunidades", {"titulo": "Link", "organizacaoId": dup}))
    assert conta.post(f"/api/organizacoes/{principal}/mesclar", {"duplicadoId": dup}).json()["oportunidades"] == 1
    assert len(conta.get(f"/api/organizacoes/{principal}").json()["oportunidades"]) == 1
