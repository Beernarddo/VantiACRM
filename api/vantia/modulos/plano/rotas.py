"""Bloqueia no servidor o que o plano da conta não inclui (não é só esconder na tela): a rota de um
módulo não liberado responde 403 com a explicação. Os planos em si são geridos pelo Console.
"""
from vantia.modulos.plano import servico
from vantia.modulos.plano.modulo import Modulo
from vantia.nucleo.acesso import UsuarioLogado
from vantia.nucleo.erros import NegocioException
from vantia.nucleo.rotas import definir_trava_de_modulo


def trava(caminho: str, usuario: UsuarioLogado) -> None:
    m = Modulo.da_rota(caminho)
    if m is None or servico.liberado(usuario.empresa_id).tem(m):
        return
    raise NegocioException(403, f"O plano da sua empresa não inclui {m.nome}. Fale com a Vantia Tech para liberar.")


def ao_subir() -> None:
    definir_trava_de_modulo(trava)
