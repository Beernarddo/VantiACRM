"""Quem MEXE num cliente (a regra é uma só, usada por cadastro, contatos, relacionamento, pós-venda,
contratos e faturamento).

O cadastro é base comum: todo mundo da empresa VÊ a ficha (para não prospectar quem já é cliente).
Mexer é de quem cuida do cliente:

- o responsável pelo cliente;
- a gestão dele: administrador e gestor sem time mexem em todos; gestor COM time, só nos clientes de
  quem é do time (ou dele mesmo), igual aos leads e às oportunidades;
- qualquer pessoa, enquanto o cliente não tem responsável.

Contratos, faturamento e os valores da Carteira seguem a mesma regra também para VER: quem não mexe
não enxerga os valores do cliente dos outros.

Fica num arquivo à parte (sem depender dos serviços) para contatos, relacionamento, contratos e
faturamento usarem sem importação em círculo.
"""
from __future__ import annotations

from vantia.modelos import Organizacao
from vantia.nucleo.acesso import Escopo
from vantia.nucleo.erros import NegocioException

SO_QUEM_CUIDA = "Só o responsável pelo cliente ou o gestor dele altera este cadastro."


def pode_por_responsavel(responsavel_id: int | None) -> bool:
    """A regra, para quem só tem o id do responsável (linhas da Carteira, contato sem empresa)."""
    return responsavel_id is None or Escopo.visivel().inclui(responsavel_id)


def pode_editar(o: Organizacao) -> bool:
    return pode_por_responsavel(o.responsavel_id)


def exigir_editar(o: Organizacao, mensagem: str = SO_QUEM_CUIDA) -> None:
    if not pode_editar(o):
        raise NegocioException(403, mensagem)
