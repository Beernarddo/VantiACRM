// Filtros comuns às tabelas do CRM (como os do Nexo): status, responsável, produto/interesse,
// período (pela data de inclusão), datas personalizadas e busca. (de telas/crm-filtros.js)
// O cartão de filtros em si é o componente CrmFiltros.vue, ao lado.

export const PERIODOS = { tudo: 'Tudo', hoje: 'Hoje', '7d': 'Últimos 7 dias', mes: 'Mês vigente', personalizado: 'Personalizado' };
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

export function intervalo(f) {
    const hoje = new Date();
    switch (f.periodo) {
        case 'hoje': return [iso(hoje), iso(hoje)];
        case '7d': return [iso(new Date(hoje.getTime() - 6 * 86400000)), iso(hoje)];
        case 'mes': return [iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)), iso(hoje)];
        case 'personalizado': return [f.de || null, f.ate || null];
        default: return [null, null];
    }
}

/** Monta a query string (sem status/página) a partir do estado dos filtros. */
export function query(f, chaveProduto) {
    const qs = new URLSearchParams();
    const [de, ate] = intervalo(f);
    if (de) qs.set('de', de);
    if (ate) qs.set('ate', ate);
    if (f.q) qs.set('q', f.q);
    // 'sem' = a fila de leads sem responsável (opção que só a gestão vê, em Leads).
    if (f.resp === 'sem') qs.set('semResponsavel', 'true');
    else if (f.resp) qs.set('responsavelId', f.resp);
    if (f.produto) qs.set(chaveProduto, f.produto);
    if (f.etapa) qs.set('etapaId', f.etapa);
    return qs;
}
