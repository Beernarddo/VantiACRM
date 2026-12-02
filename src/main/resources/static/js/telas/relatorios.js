// Relatório de vendas por vendedor e motivos de perda, num período.
import { api } from '../api.js';
import { html, montar, aviso } from '../ui.js';
import { reais, data } from '../comum.js';

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
function periodos() {
    const hoje = new Date();
    const ini = (a, m, d = 1) => new Date(a, m, d);
    return {
        'mes': ['Este mês', ini(hoje.getFullYear(), hoje.getMonth()), hoje],
        'mes-passado': ['Mês passado', ini(hoje.getFullYear(), hoje.getMonth() - 1), ini(hoje.getFullYear(), hoje.getMonth(), 0)],
        '90': ['Últimos 90 dias', new Date(hoje.getTime() - 89 * 86400000), hoje],
        'ano': ['Este ano', ini(hoje.getFullYear(), 0), hoje],
    };
}
const estado = { periodo: 'mes', de: null, ate: null };

export const abasRelatorio = aba => html`
    <div class="abas" role="tablist">
        <button role="tab" type="button" aria-selected="${aba === 'vendas'}" data-rel="">Vendas por vendedor</button>
        <button role="tab" type="button" aria-selected="${aba === 'inspecao'}" data-rel="inspecao">Inspeção do pipeline</button>
    </div>`;

export async function tela(el, ctx) {
    if (ctx.params[0] === 'inspecao') return (await import('./inspecao.js?v=1')).tela(el, ctx);
    const P = periodos();
    if (estado.periodo !== 'outro') [, estado.de, estado.ate] = P[estado.periodo].map((v, i) => (i ? iso(v) : v));
    const r = await api.get(`/api/relatorios/vendas?de=${estado.de}&ate=${estado.ate}`);
    const pct = v => (v == null ? '—' : v + '%');

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Relatórios</h1><p class="suave">Vendas por vendedor de ${data(r.de)} a ${data(r.ate)}</p></div>
        </div>
        ${abasRelatorio('vendas')}
        <div class="barra-filtros">
            <label class="filtro-inline"><span class="suave pequeno">Período</span>
                <select data-periodo>
                    ${Object.entries(P).map(([k, [nome]]) => html`<option value="${k}" ${k === estado.periodo ? 'selected' : ''}>${nome}</option>`)}
                    <option value="outro" ${estado.periodo === 'outro' ? 'selected' : ''}>Escolher datas</option>
                </select></label>
            ${estado.periodo === 'outro' ? html`
                <input type="date" data-de value="${estado.de}" aria-label="De" style="width:auto">
                <input type="date" data-ate value="${estado.ate}" aria-label="Até" style="width:auto">
                <button class="botao secundario mini" type="button" data-aplicar>Aplicar</button>` : ''}
        </div>

        <section class="cartao" style="padding:8px 12px">
            <div class="tabela-rolagem alta"><table>
                <thead><tr>
                    <th>Vendedor</th><th class="num">Criadas</th><th class="num">Ganhas</th><th class="num">Valor ganho</th>
                    <th class="num">Perdidas</th><th class="num">Conversão</th><th class="num opcional">Ticket médio</th>
                    <th class="num opcional">Atividades</th><th class="num opcional">Ligações</th>
                </tr></thead>
                <tbody>
                    ${r.vendedores.map(l => linha(l, pct))}
                    ${linha(r.total, pct, true)}
                </tbody>
            </table></div>
            <p class="suave pequeno" style="margin:8px 12px">Conversão = ganhas ÷ (ganhas + perdidas) fechadas no período. Atividades = concluídas no período.</p>
        </section>

        <section class="cartao">
            <h2>Motivos de perda</h2>
            ${r.motivosPerda.length ? html`
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Motivo</th><th class="num">Oportunidades</th><th class="opcional">% das perdas</th><th class="num">Valor perdido</th></tr></thead>
                    <tbody>${(() => {
                        const total = r.motivosPerda.reduce((s, m) => s + m.quantidade, 0) || 1;
                        return r.motivosPerda.map(m => {
                            const pct = Math.round(100 * m.quantidade / total);
                            return html`<tr><td>${m.motivo}</td><td class="num">${m.quantidade}</td>
                                <td class="opcional"><div class="barra-pct"><div class="trilha-pct"><span style="width:${pct}%"></span></div><em>${pct}%</em></div></td>
                                <td class="num">${reais(m.valor)}</td></tr>`;
                        });
                    })()}</tbody>
                </table></div>` : html`<p class="suave">Nenhuma oportunidade perdida no período.</p>`}
        </section>`);

    el.querySelectorAll('[data-rel]').forEach(b => b.addEventListener('click', () => ctx.ir('relatorios' + (b.dataset.rel ? '/' + b.dataset.rel : ''))));
    el.querySelector('[data-periodo]').addEventListener('change', e => { estado.periodo = e.target.value; tela(el, ctx); });
    el.querySelector('[data-aplicar]')?.addEventListener('click', () => {
        const de = el.querySelector('[data-de]').value, ate = el.querySelector('[data-ate]').value;
        if (!de || !ate) return aviso('Escolha as duas datas.', 'erro');
        estado.de = de; estado.ate = ate;
        tela(el, ctx).catch(e => aviso(e.message, 'erro'));
    });
}

function linha(l, pct, total = false) {
    const Tag = total ? 'strong' : 'span';
    const c = v => html`<${Tag}>${v}</${Tag}>`;
    return html`
        <tr ${total ? html`style="background:var(--nevoa)"` : ''}>
            <td>${c(l.vendedor.nome)}</td>
            <td class="num">${c(l.criadas)}</td>
            <td class="num">${c(l.ganhas)}</td>
            <td class="num">${c(reais(l.valorGanho))}</td>
            <td class="num">${c(l.perdidas)}</td>
            <td class="num">${c(pct(l.conversao))}</td>
            <td class="num opcional">${c(reais(l.ticketMedio))}</td>
            <td class="num opcional">${c(l.atividades)}</td>
            <td class="num opcional">${c(l.ligacoes)}</td>
        </tr>`;
}
