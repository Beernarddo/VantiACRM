"""QR code em SVG (sem imagem externa nem biblioteca no navegador)."""
from __future__ import annotations

import segno


def svg(texto: str) -> str:
    try:
        qr = segno.make(texto, error="m", micro=False, boost_error=False)
        linhas = [list(linha) for linha in qr.matrix_iter(scale=1, border=2)]
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("Não foi possível gerar o QR code.") from e
    h, w = len(linhas), len(linhas[0])
    caminho = "".join(f"M{x} {y}h1v1h-1z" for y, linha in enumerate(linhas) for x, ponto in enumerate(linha) if ponto)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="#fff"/><path fill="#000" d="{caminho}"/></svg>')
