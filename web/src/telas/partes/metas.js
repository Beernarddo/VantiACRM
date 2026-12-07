// Apoio da tela de Metas (Metas.vue e FormMetas.vue).

/** "2026-12" -> "Dezembro de 2026". */
export function nomeMes(m) {
    const [a, n] = m.split('-').map(Number);
    const s = new Date(a, n - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' });
    return s[0].toUpperCase() + s.slice(1);
}
