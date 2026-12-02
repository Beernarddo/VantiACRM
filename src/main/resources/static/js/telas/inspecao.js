// Relatórios > Inspeção do pipeline: o que mudou no período (entrou, avançou, voltou, mudou de
// valor, previsão escorregou, ganhou, perdeu). Para a reunião semanal de vendas.
import { api } from '../api.js';
import { html, montar, aviso, dataHora } from '../ui.js';
import { reais, data, filtroResponsavel } from '../comum.js';


const TIPOS = {
    CRIADA: { nome: 'Entraram', cor: '', texto: e => `entrou em "${e.depois}"` },
    AVANCOU: { nome: 'Avançaram', cor: 'verde', texto: e => `avançou de "${e.antes}" para "${e.depois}"` },
    VOLTOU: { nome: 'Voltaram', cor: 'ambar', texto: e => `voltou de "${e.antes}" para "${e.depois}"` },
    VALOR_SUBIU: { nome: 'Valor subiu', cor: 'verde', texto: e => `valor de ${reais(e.valorAntes)} para ${reais(e.valorDepois)}` },
    VALOR_CAIU: { nome: 'Valor caiu', cor: 'ambar', texto: e => `valor de ${reais(e.valorAntes)} para ${reais(e.valorDepois)}` },
    ESCORREGOU: { nome: 'Previsão escorregou', cor: 'vermelho', texto: e => `previsão de ${data(e.antes)} para ${data(e.depois)}` },
    ANTECIPOU: { nome: 'Previsão antecipada', cor: 'verde', texto: e => `previsão de ${data(e.antes)} para ${data(e.depois)}` },
    GANHA: { nome: 'Ganhas', cor: 'verde', texto: () => 'ganha' },
    PERDIDA: { nome: 'Perdidas', cor: 'vermelho', texto: e => `perdida${e.depois ? ' · ' + e.depois : ''}` },
    REABERTA: { nome: 'Reabertas', cor: '', texto: e => `reaberta em "${e.depois}"` },
};
const abasRelatorio = aba => html`
    <div class="abas" role="tablist">
        <button role="tab" type="button" aria-selected="${aba === 'vendas'}" data-rel="">Vendas por vendedor</button>
        <button role="tab" type="button" aria-selected="${aba === 'inspecao'}" data-rel="inspecao">Inspeção do pipeline</button>
    </div>`;
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const estado = { dias: 7, de: null, ate: null, resp: null, tipo: null };

export async function tela(el, ctx) {
    if (estado.dias) { const hoje = new Date(); estado.ate = iso(hoje); estado.de = iso(new Date(hoje.getTime() - (estado.dias - 1) * 864e5)); }
    const [r, filtro] = await Promise.all([
        api.get(`/api/relatorios/inspecao?de=${estado.de}&ate=${estado.ate}${estado.resp ? '&responsavelId=' + estado.resp : ''}`),
        filtroResponsavel(ctx, estado.resp, v => { estado.resp = v; tela(el, ctx); }),
    ]);
    const eventos = estado.tipo ? r.eventos.filter(e => e.tipo === estado.tipo) : r.eventos;
    const cartao = k => {
        const c = r.resumo[k];
        return html`<button type="button" class="cartao indicador insp ${estado.tipo === k ? 'ativo' : ''}" data-tipo="${k}" aria-pressed="${estado.tipo === k}">
            <div class="rotulo-ind">${TIPOS[k].nome}</div><div class="valor">${c ? c.quantidade : 0}</div>
            <div class="detalhe">${c ? reais(c.valor) : '—'}</div></button>`;
    };

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Relatórios</h1><p class="suave">O que mudou no pipeline de ${data(r.de)} a ${data(r.ate)}.</p></div>
        </div>
        ${abasRelatorio('inspecao')}
        <div class="barra-filtros">
            <label class="filtro-inline"><span class="suave pequeno">Período</span>
                <select data-dias>
                    <option value="7" ${estado.dias === 7 ? 'selected' : ''}>Últimos 7 dias</option>
                    <option value="14" ${estado.dias === 14 ? 'selected' : ''}>Últimos 14 dias</option>
                    <option value="30" ${estado.dias === 30 ? 'selected' : ''}>Últimos 30 dias</option>
                    <option value="0" ${!estado.dias ? 'selected' : ''}>Escolher datas</option>
                </select></label>
            ${!estado.dias ? html`
                <input type="date" data-de value="${estado.de}" aria-label="De" style="width:auto">
                <input type="date" data-ate value="${estado.ate}" aria-label="Até" style="width:auto">
                <button class="botao secundario mini" type="button" data-aplicar>Aplicar</button>` : ''}
            ${filtro.html}
        </div>
        <div class="grade-insp">${['CRIADA', 'AVANCOU', 'VOLTOU', 'ESCORREGOU', 'VALOR_SUBIU', 'VALOR_CAIU', 'GANHA', 'PERDIDA'].map(cartao)}</div>
        <section class="cartao" style="padding:8px 12px">
            ${eventos.length ? html`<div class="tabela-rolagem alta"><table>
                <thead><tr><th>Quando</th><th>Oportunidade</th><th>O que mudou</th><th class="opcional">Responsável</th><th class="opcional">Feito por</th></tr></thead>
                <tbody>${eventos.map(e => html`<tr>
                    <td class="suave">${dataHora(e.quando)}</td>
                    <td><a href="#/oportunidade/${e.oportunidade.id}">${e.oportunidade.nome}</a></td>
                    <td><span class="selo ${TIPOS[e.tipo].cor}">${TIPOS[e.tipo].nome}</span> ${TIPOS[e.tipo].texto(e)}</td>
                    <td class="opcional">${e.responsavel?.nome || '—'}</td>
                    <td class="opcional">${e.usuario?.nome || 'Automação'}</td>
                </tr>`)}</tbody></table></div>
                ${r.cortado ? html`<p class="suave pequeno" style="margin:8px 12px">Mostrando as 500 mudanças mais recentes. Diminua o período para ver tudo.</p>` : ''}`
                : html`<div class="vazio"><strong>Nada mudou${estado.tipo ? ' deste tipo' : ''} no período</strong>As mudanças passam a ser registradas a partir de agora.</div>`}
        </section>`);

    filtro.ligar(el);
    el.querySelectorAll('[data-rel]').forEach(b => b.addEventListener('click', () => ctx.ir('relatorios' + (b.dataset.rel ? '/' + b.dataset.rel : ''))));
    el.querySelectorAll('[data-tipo]').forEach(b => b.addEventListener('click', () => { estado.tipo = estado.tipo === b.dataset.tipo ? null : b.dataset.tipo; tela(el, ctx); }));
    el.querySelector('[data-dias]').addEventListener('change', e => { estado.dias = Number(e.target.value); tela(el, ctx); });
    el.querySelector('[data-aplicar]')?.addEventListener('click', () => {
        const de = el.querySelector('[data-de]').value, ate = el.querySelector('[data-ate]').value;
        if (!de || !ate) return aviso('Escolha as duas datas.', 'erro');
        estado.de = de; estado.ate = ate;
        tela(el, ctx);
    });
}
