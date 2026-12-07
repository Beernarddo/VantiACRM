"""Console Vantia (a área da equipe da Vantia Tech, fora das empresas clientes).

As regras estão divididas por assunto; este arquivo é a fachada com os nomes que o resto do sistema usa:
- contas.py     : contas dos clientes, carteira (painel), teste grátis e "entrar como suporte" (ContaService);
- operadores.py : login do Console e a equipe da Vantia (OperadorService);
- saude.py      : uso, implantação e risco de cada conta (SaudeContas).

`verificar_testes()` é chamada pelo vantia/trabalhador.py no minuto 5 de cada hora (lista ROTINAS de lá).
"""
from vantia.modulos.console import contas, operadores, saude  # noqa: F401
from vantia.modulos.console.contas import MOTIVO_TESTE, verificar_testes  # noqa: F401
from vantia.modulos.console.operadores import criar_iniciais  # noqa: F401
