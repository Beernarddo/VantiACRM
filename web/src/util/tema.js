// Tema (claro / escuro / automático pelo sistema). O mesmo código roda no <head> do index.html para não piscar.
export const TEMAS = { claro: 'Claro', escuro: 'Escuro', auto: 'Automático (do sistema)' };
const CHAVE_TEMA = 'vantia.tema';

export function temaAtual() {
    try { return localStorage.getItem(CHAVE_TEMA) || 'claro'; } catch { return 'claro'; }
}

/** Aplica e guarda o tema ('claro' | 'escuro' | 'auto'). */
export function aplicarTema(tema) {
    const raiz = document.documentElement;
    raiz.removeAttribute('data-tema');
    raiz.removeAttribute('data-tema-auto');
    if (tema === 'escuro') raiz.dataset.tema = 'escuro';
    else if (tema === 'auto') raiz.setAttribute('data-tema-auto', '');
    try { localStorage.setItem(CHAVE_TEMA, tema); } catch { /* sem armazenamento: vale só agora */ }
}
