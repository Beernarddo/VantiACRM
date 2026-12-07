// Avisos rápidos no canto da tela (ok ou erro). Funciona de qualquer lugar, dentro ou fora de componente.
export function aviso(msg, tipo = 'ok') {
    const caixa = document.getElementById('avisos');
    if (!caixa) return;
    const a = document.createElement('div');
    a.className = 'aviso' + (tipo === 'erro' ? ' erro' : '');
    a.textContent = msg;
    caixa.appendChild(a);
    while (caixa.children.length > 3) caixa.firstElementChild.remove();
    setTimeout(() => a.remove(), tipo === 'erro' ? 6000 : 3500);
}

export function limparAvisos() {
    document.getElementById('avisos')?.replaceChildren();
}
