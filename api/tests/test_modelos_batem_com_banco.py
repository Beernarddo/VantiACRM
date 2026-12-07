"""Confere que os modelos (vantia/modelos) batem com o banco criado pelas migrações.

Usa o banco configurado (o mesmo dos outros testes) e aplica as migrações antes, se faltar alguma.

Para cada modelo:
- toda coluna do modelo existe na tabela;
- toda coluna NOT NULL sem default da tabela existe no modelo;
- os tipos são compatíveis (texto/inteiro/numérico/data/data-hora/booleano/binário), com o mesmo
  tamanho (texto), a mesma precisão/escala (numérico) e a mesma obrigatoriedade (NOT NULL);
- as chaves estrangeiras declaradas no modelo existem no banco;
- coluna de enum é VARCHAR no banco (nada de tipo enum nativo) e cabe todos os nomes do enum.
"""
from __future__ import annotations

import pytest
from sqlalchemy import (
    BigInteger, Boolean, Date, DateTime, Enum, Integer, LargeBinary, Numeric, SmallInteger, String, create_engine, inspect, text,
)
from sqlalchemy.orm import configure_mappers

import vantia.modelos as modelos
from vantia.modelos import MODELOS
from vantia.nucleo.db import Base, DaEmpresa



def _categoria(tipo) -> str:
    # A ordem importa: Enum é String, DateTime não é Date, BigInteger é Integer.
    if isinstance(tipo, Boolean):
        return "booleano"
    if isinstance(tipo, (Integer, BigInteger, SmallInteger)):
        return "inteiro"
    if isinstance(tipo, Numeric):  # inclui Float
        return "numerico"
    if isinstance(tipo, DateTime):
        return "data-hora"
    if isinstance(tipo, Date):
        return "data"
    if isinstance(tipo, LargeBinary):
        return "binario"
    if isinstance(tipo, (String, Enum)):
        return "texto"
    return f"outro({tipo!r})"


@pytest.fixture(scope="module")
def banco():
    from vantia.config import config
    from vantia.migrar import migrar
    migrar()
    engine = create_engine(config().db_url_admin)
    with engine.connect() as con:
        yield inspect(con), con
    engine.dispose()


def test_mapeamentos_configuram():
    configure_mappers()


def test_sao_as_30_entidades_e_todas_estao_mapeadas():
    # As 30 do Java + Contrato (V32) + Faturamento (V34).
    assert len(MODELOS) == 32 and len(set(MODELOS)) == 32
    mapeadas = {m.class_ for m in Base.registry.mappers if m.class_.__module__.startswith("vantia.modelos")}
    assert mapeadas == set(MODELOS)
    for nome in modelos.__all__:
        assert hasattr(modelos, nome), f"vantia.modelos não exporta {nome}"


@pytest.mark.parametrize("modelo", MODELOS, ids=lambda m: m.__name__)
def test_modelo_bate_com_a_tabela(modelo, banco):
    insp, _ = banco
    tabela = modelo.__table__
    assert insp.has_table(tabela.name), f"tabela {tabela.name} não existe no banco"
    no_banco = {c["name"]: c for c in insp.get_columns(tabela.name)}
    erros: list[str] = []

    # Empresa é a única sem empresa_id; as demais herdam de DaEmpresa.
    assert issubclass(modelo, DaEmpresa) == ("empresa_id" in no_banco), "DaEmpresa x coluna empresa_id"

    for col in tabela.columns:
        b = no_banco.get(col.name)
        if b is None:
            erros.append(f"{col.name}: está no modelo e não existe na tabela")
            continue
        cm, cb = _categoria(col.type), _categoria(b["type"])
        if cm != cb:
            erros.append(f"{col.name}: tipo {cm} no modelo, {cb} no banco ({b['type']!r})")
            continue
        if cm == "texto" and col.type.length != b["type"].length:
            erros.append(f"{col.name}: tamanho {col.type.length} no modelo, {b['type'].length} no banco")
        if cm == "numerico" and (col.type.precision, col.type.scale) != (b["type"].precision, b["type"].scale):
            erros.append(f"{col.name}: numeric({col.type.precision},{col.type.scale}) no modelo, "
                         f"numeric({b['type'].precision},{b['type'].scale}) no banco")
        if cm == "inteiro" and isinstance(col.type, BigInteger) != isinstance(b["type"], BigInteger):
            erros.append(f"{col.name}: inteiro de tamanho diferente (modelo {col.type!r}, banco {b['type']!r})")
        if bool(col.nullable) != bool(b["nullable"]):
            erros.append(f"{col.name}: nullable={col.nullable} no modelo, {b['nullable']} no banco")
        if isinstance(col.type, Enum):
            if col.type.native_enum:
                erros.append(f"{col.name}: enum nativo (tem de ser VARCHAR)")
            maior = max(len(n) for n in col.type.enums)
            if maior > b["type"].length:
                erros.append(f"{col.name}: nome de enum com {maior} letras não cabe em varchar({b['type'].length})")
            if set(col.type.enums) != set(col.type.enum_class.__members__):
                erros.append(f"{col.name}: o enum não é gravado pelo NOME")

    for nome, b in no_banco.items():
        if nome not in tabela.columns and not b["nullable"] and b["default"] is None and not b.get("identity"):
            erros.append(f"{nome}: NOT NULL sem default na tabela e não existe no modelo")

    pk_banco = set(insp.get_pk_constraint(tabela.name)["constrained_columns"])
    if {c.name for c in tabela.primary_key.columns} != pk_banco:
        erros.append(f"chave primária diferente: banco {pk_banco}")

    fks_banco = {(fk["constrained_columns"][0], fk["referred_table"], fk["referred_columns"][0])
                 for fk in insp.get_foreign_keys(tabela.name) if len(fk["constrained_columns"]) == 1}
    for fk in tabela.foreign_keys:
        alvo_tabela, alvo_coluna = fk.target_fullname.split(".")
        if (fk.parent.name, alvo_tabela, alvo_coluna) not in fks_banco:
            erros.append(f"{fk.parent.name}: chave estrangeira para {fk.target_fullname} não existe no banco")

    assert not erros, f"{modelo.__name__} ({tabela.name}):\n  " + "\n  ".join(erros)


def test_banco_nao_tem_tipo_enum_nativo(banco):
    _, con = banco
    assert con.execute(text("select count(*) from pg_type where typtype = 'e'")).scalar_one() == 0


def test_valores_padrao_ja_na_criacao():
    """Como no Java: o objeto nasce com os valores padrão, antes de gravar."""
    from decimal import Decimal

    from vantia.modelos import Lead, LeadStatus, Mensagem, MensagemDirecao, MensagemStatus, Oportunidade, Usuario

    lead = Lead(razao_social="X")
    assert lead.status is LeadStatus.NOVO and lead.criado_em is not None and lead.empresa_id is None
    op = Oportunidade(titulo="Y")
    assert op.valor == Decimal("0") and op.categoria.name == "PIPELINE" and op.etapa_desde is not None
    assert Usuario(nome="A", email="  Fulano@Exemplo.COM ", senha_hash="h", papel="ADMIN").email == "fulano@exemplo.com"
    recebida = Mensagem(canal="WHATSAPP", direcao=MensagemDirecao.RECEBIDA, numero="1", texto="oi")
    assert recebida.status is MensagemStatus.RECEBIDA and recebida.lida is False
    enviada = Mensagem(canal="WHATSAPP", direcao=MensagemDirecao.ENVIADA, numero="1", texto="oi")
    assert enviada.status is MensagemStatus.ENVIADA and enviada.lida is True


def test_gravar_e_ler_de_verdade(banco):
    """Grava uma empresa com um pouco de tudo, lê de volta e desfaz. Pega erro de mapeamento que a
    comparação de colunas não pega (enum, relacionamento, gatilhos de telefone e de atualizado_em)."""
    import datetime as dt

    from sqlalchemy.orm import Session

    from vantia.modelos import (
        Anexo, Atividade, AtividadeTipo, Contato, Empresa, Etapa, Lead, Oportunidade, OportunidadeStatus,
        Organizacao, Papel, Usuario,
    )

    _, con = banco
    t = con.begin_nested() if con.in_transaction() else con.begin()
    s = Session(bind=con, expire_on_commit=False, join_transaction_mode="create_savepoint")
    try:
        emp = Empresa(nome="Empresa de teste dos modelos")
        s.add(emp)
        s.flush()
        u = Usuario(nome="Ana", email=" ANA.modelos@teste.local ", senha_hash="x", papel=Papel.ADMIN, empresa_id=emp.id)
        etapa = Etapa(nome="Proposta", ordem=1, probabilidade=50, empresa_id=emp.id)
        org = Organizacao(nome="Cliente", telefone="(11) 3333-4444", responsavel=u, empresa_id=emp.id)
        s.add_all([u, etapa, org])
        s.flush()
        contato = Contato(nome="Zé", telefone="(11) 3333-4444", celular="11 9 8888-7777", organizacao=org, empresa_id=emp.id)
        lead = Lead(razao_social="Interessado", telefone="+55 (11) 91234-5678", responsavel=u, empresa_id=emp.id)
        op = Oportunidade(titulo="Venda", etapa=etapa, responsavel=u, organizacao=org, contato=contato, empresa_id=emp.id)
        atv = Atividade(tipo=AtividadeTipo.TAREFA, titulo="Ligar", responsavel=u, criado_por=u, oportunidade=op, empresa_id=emp.id)
        anexo = Anexo(organizacao=org, nome="a.txt", tipo="text/plain", conteudo=b"abc", usuario=u, empresa_id=emp.id)
        s.add_all([contato, lead, op, atv, anexo])
        s.flush()

        assert u.email == "ana.modelos@teste.local"
        assert org.busca_telefones == "1133334444"
        # Como no Java: tira tudo que não é dígito nem espaço (os espaços da máscara ficam).
        assert contato.busca_telefones == "11 33334444 11 9 88887777"
        assert lead.busca_telefone == "5511912345678"
        assert anexo.tamanho == 3
        # No banco o enum é o NOME, em texto.
        assert con.execute(text("select papel from usuarios where id = :i"), {"i": u.id}).scalar_one() == "ADMIN"
        assert con.execute(text("select status from oportunidades where id = :i"), {"i": op.id}).scalar_one() == "ABERTA"

        # Alteração: atualizado_em renova e o telefone é reindexado.
        antes = dt.datetime(2000, 1, 1)
        con.execute(text("update organizacoes set atualizado_em = :a where id = :i"), {"a": antes, "i": org.id})
        s.expire(org)
        org.telefone = "11 5555-0000"
        s.flush()
        assert org.busca_telefones == "1155550000" and org.atualizado_em > antes

        s.expire_all()
        op2 = s.get(Oportunidade, op.id)
        assert op2.status is OportunidadeStatus.ABERTA and op2.etapa.nome == "Proposta"
        assert op2.responsavel.papel is Papel.ADMIN and op2.contato.organizacao.nome == "Cliente"
        assert s.get(Anexo, anexo.id).conteudo == b"abc"
        atv2 = s.get(Atividade, atv.id)
        atv2.concluir(True)
        s.flush()
        assert atv2.concluida and atv2.concluida_em is not None and atv2.criado_por.id == u.id
    finally:
        s.close()
        t.rollback()
