"""Preenche a coluna de "só dígitos" dos telefones que já existiam antes da V5, para a busca por
número achar também os registros antigos."""
from vantia.migrar import executar


def migrar(con):
    for tabela, destino in (("organizacoes", "busca_telefones"), ("leads", "busca_telefone"), ("contatos", "busca_telefones")):
        executar(con,
            f"update {tabela} set {destino} = nullif(regexp_replace(telefone, '\\D', '', 'g'), '') where telefone is not null")
