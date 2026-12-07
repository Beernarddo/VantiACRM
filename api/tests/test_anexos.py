"""Anexos na ficha do cliente e da oportunidade."""
from vantia.modulos.anexo import servico


def _anexar(pessoa, param, alvo, nome, conteudo, tipo="application/pdf"):
    return pessoa.c.post("/api/anexos", params={param: alvo}, headers=pessoa.h, files={"arquivo": (nome, conteudo, tipo)})


def test_anexos_do_cliente_e_da_oportunidade(conta, nova_conta):
    a = conta
    v1 = a.novo_usuario("VENDEDOR")
    v2 = a.novo_usuario("VENDEDOR")
    cli = v1.post("/api/organizacoes", {"nome": "Hotel Azul"}).json()["id"]
    op = v1.post("/api/oportunidades", {"titulo": "Link", "organizacaoId": cli}).json()["id"]

    r = _anexar(v1, "organizacaoId", cli, "../../contrato.pdf", b"PDF-1")
    assert r.status_code == 201, r.text
    anexo = r.json()["id"]
    assert r.json()["tamanho"] == 5 and r.json()["tipo"] == "application/pdf" and r.json()["usuarioId"] == v1.id
    lista = v2.get(f"/api/anexos?organizacaoId={cli}").json()
    assert len(lista) == 1
    assert lista[0]["nome"] == "contrato.pdf" and set(lista[0]) == {"id", "nome", "tipo", "tamanho", "usuarioId", "usuarioNome", "criadoEm"}
    baixado = v2.get(f"/api/anexos/{anexo}/arquivo")
    assert baixado.content == b"PDF-1"
    assert baixado.headers["content-type"] == "application/octet-stream" and baixado.headers["content-disposition"].startswith("attachment")
    assert baixado.headers["x-content-type-options"] == "nosniff"
    assert v2.delete(f"/api/anexos/{anexo}").status_code == 403  # só quem enviou ou a gestão

    r = _anexar(v1, "oportunidadeId", op, "proposta.pdf", bytes([1, 2, 3]))
    assert r.status_code == 201, r.text
    anexo_op = r.json()["id"]
    assert v2.get(f"/api/anexos?oportunidadeId={op}").status_code == 404  # oportunidade de outro vendedor
    assert v2.get(f"/api/anexos/{anexo_op}/arquivo").status_code == 404
    assert len(a.get(f"/api/anexos?oportunidadeId={op}").json()) == 1
    assert _anexar(v1, "oportunidadeId", op, "virus.exe", b"\x01").status_code == 400
    assert _anexar(v1, "oportunidadeId", op, "pagina.HTML", b"\x01").json()["erro"] == "Tipo de arquivo não permitido."
    # Regras de entrada.
    assert a.get("/api/anexos").json()["erro"] == "Informe o cliente ou a oportunidade."
    sem_alvo = a.c.post("/api/anexos", headers=a.h, files={"arquivo": ("x.pdf", b"1", "application/pdf")})
    assert sem_alvo.status_code == 400 and sem_alvo.json()["erro"] == "Anexe ao cliente ou à oportunidade."
    assert _anexar(a, "organizacaoId", cli, "vazio.pdf", b"").json()["erro"] == "Escolha um arquivo."
    assert a.c.post("/api/anexos", params={"organizacaoId": cli}, headers=a.h).json()["erro"] == "Escolha um arquivo."
    grande = _anexar(a, "organizacaoId", cli, "grande.bin", b"0" * (servico.MAX_ARQUIVO + 1))
    assert grande.status_code == 413 and grande.json()["erro"] == "Arquivo maior que 5 MB."
    # O alvo também pode vir como campo do formulário; acento no nome vai e volta.
    r = a.c.post("/api/anexos", headers=a.h, data={"organizacaoId": str(cli)}, files={"arquivo": ("relatório final.txt", b"oi", "text/plain")})
    assert r.status_code == 201 and r.json()["nome"] == "relatório final.txt"
    assert "relat%C3%B3rio%20final.txt" in a.get(f"/api/anexos/{r.json()['id']}/arquivo").headers["content-disposition"]
    # O histórico da oportunidade registra o anexo.
    assert "Anexou o arquivo" in a.get(f"/api/oportunidades/{op}").text

    b = nova_conta()
    assert b.get(f"/api/anexos/{anexo}/arquivo").status_code == 404
    assert b.delete(f"/api/anexos/{anexo}").status_code == 404
    assert b.get(f"/api/anexos?organizacaoId={cli}").status_code == 404
    assert _anexar(b, "organizacaoId", cli, "x.pdf", b"\x01").status_code == 404

    # Excluir a oportunidade leva os anexos dela.
    assert a.delete(f"/api/oportunidades/{op}").status_code == 204
    assert a.get(f"/api/anexos/{anexo_op}/arquivo").status_code == 404
    assert v1.delete(f"/api/anexos/{anexo}").status_code == 204
    assert v2.get(f"/api/anexos?organizacaoId={cli}").json()[0]["nome"] == "relatório final.txt"


def test_nome_seguro():
    assert servico.nome_seguro("C:\\pasta\\nota fiscal.pdf") == "nota fiscal.pdf"
    assert servico.nome_seguro('a<b>:"c"?.txt') == "a_b___c__.txt"
    assert servico.nome_seguro("..") == "arquivo" and servico.nome_seguro(None) == "arquivo"
    assert servico.nome_seguro("x" * 300 + ".pdf").endswith(".pdf") and len(servico.nome_seguro("x" * 300 + ".pdf")) == 200
