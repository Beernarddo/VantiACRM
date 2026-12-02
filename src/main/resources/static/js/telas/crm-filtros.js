// Filtros comuns às tabelas do CRM (como os do Nexo): status, responsável, produto/interesse,
// período (pela data de inclusão), datas personalizadas e busca.
import { html } from '../ui.js';
import { gerencia, equipe } from '../comum.js';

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
    if (f.resp) qs.set('responsavelId', f.resp);
    if (f.produto) qs.set(chaveProduto, f.produto);
    if (f.etapa) qs.set('etapaId', f.etapa);
    return qs;
}

/**
 * HTML do cartão de filtros. opcoes: { status: [[valor, nome]], rotuloProduto, produtos: [], etapas? }.
 */
export async function cartaoFiltros(ctx, f, opcoes) {
    const time = gerencia(ctx) ? await equipe() : [];
    return html`
        <div class="cartao filtros filtros-crm">
            <div class="campo"><label for="cf-status">Status</label>
                <select id="cf-status" data-f="status">
                    ${opcoes.status.map(([v, n]) => html`<option value="${v}" ${v === f.status ? 'selected' : ''}>${n}</option>`)}
                </select></div>
            ${opcoes.etapas ? html`
                <div class="campo"><label for="cf-etapa">Etapa</label>
                    <select id="cf-etapa" data-f="etapa"><option value="">Todas</option>
                        ${opcoes.etapas.map(e => html`<option value="${e.id}" ${String(e.id) === String(f.etapa ?? '') ? 'selected' : ''}>${e.nome}</option>`)}
                    </select></div>` : ''}
            ${gerencia(ctx) ? html`
                <div class="campo"><label for="cf-resp">Responsável</label>
                    <select id="cf-resp" data-f="resp"><option value="">Todos</option>
                        ${time.map(u => html`<option value="${u.id}" ${String(u.id) === String(f.resp ?? '') ? 'selected' : ''}>${u.nome}</option>`)}
                    </select></div>` : ''}
            <div class="campo"><label for="cf-prod">${opcoes.rotuloProduto}</label>
                <select id="cf-prod" data-f="produto"><option value="">Todos</option>
                    ${opcoes.produtos.map(p => html`<option ${p === f.produto ? 'selected' : ''}>${p}</option>`)}
                </select></div>
            <div class="campo"><label for="cf-periodo">Período (inclusão)</label>
                <select id="cf-periodo" data-f="periodo">
                    ${Object.entries(PERIODOS).map(([k, n]) => html`<option value="${k}" ${k === f.periodo ? 'selected' : ''}>${n}</option>`)}
                </select></div>
            ${f.periodo === 'personalizado' ? html`
                <div class="campo"><label for="cf-de">Data de</label><input id="cf-de" type="date" data-f="de" value="${f.de || ''}"></div>
                <div class="campo"><label for="cf-ate">Data até</label><input id="cf-ate" type="date" data-f="ate" value="${f.ate || ''}"></div>` : ''}
            <div class="campo campo-busca-crm"><label for="cf-q">Busca</label>
                <input id="cf-q" type="search" data-f="q" value="${f.q || ''}" placeholder="${opcoes.placeholder}"></div>
            <div class="campo"><span class="rotulo">&nbsp;</span><button class="botao secundario" type="button" data-limpar>Limpar filtros</button></div>
        </div>`;
}

/** Liga os filtros: aoMudar() é chamado depois de atualizar o objeto f. */
export function ligarFiltros(el, f, padrao, aoMudar) {
    let t;
    el.querySelectorAll('[data-f]').forEach(c => {
        const evento = c.dataset.f === 'q' ? 'input' : 'change';
        c.addEventListener(evento, () => {
            f[c.dataset.f] = c.value || null;
            f.pagina = 0;
            clearTimeout(t);
            t = setTimeout(async () => {
                await aoMudar();
                if (c.dataset.f === 'q') {
                    const campo = el.querySelector('[data-f=q]');
                    campo?.focus(); campo?.setSelectionRange(campo.value.length, campo.value.length);
                }
            }, c.dataset.f === 'q' ? 350 : 0);
        });
    });
    el.querySelector('[data-limpar]')?.addEventListener('click', () => { Object.assign(f, padrao(), { pagina: 0 }); aoMudar(); });
}
