// Lista de oportunidades, com abas por status, busca e filtro de responsável.
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { reais, data, seloStatus, formOportunidade, filtroResponsavel, paginacao } from '../comum.js';

const ABAS = { abertas: ['ABERTA', 'Abertas'], ganhas: ['GANHA', 'Ganhas'], perdidas: ['PERDIDA', 'Perdidas'], todas: ['TODAS', 'Todas'] };
const estado = { q: '', resp: null, pagina: 0 };

export async function tela(el, ctx) {
    const aba = ABAS[ctx.params[0]] ? ctx.params[0] : 'abertas';
    const [status] = ABAS[aba];
    const qs = new URLSearchParams({ status, q: estado.q, pagina: estado.pagina });
    if (estado.resp) qs.set('responsavelId', estado.resp);
    const [r, filtro] = await Promise.all([
        api.get('/api/oportunidades?' + qs),
        filtroResponsavel(ctx, estado.resp, v => { estado.resp = v; estado.pagina = 0; tela(el, ctx); }),
    ]);

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Oportunidades</h1><p class="suave">${r.total} encontrada(s)</p></div>
            <button class="botao" type="button" data-nova>Nova oportunidade</button>
        </div>
        <div class="abas" role="tablist">
            ${Object.entries(ABAS).map(([k, [, nome]]) => html`
                <button role="tab" type="button" aria-selected="${k === aba}" data-aba="${k}">${nome}</button>`)}
        </div>
        <div class="barra-filtros">
            <input type="search" data-busca-lista placeholder="Buscar por título ou empresa" value="${estado.q}" aria-label="Buscar">
            ${filtro.html}
        </div>
        <div class="cartao" style="padding:8px 12px">
            ${r.itens.length ? html`
                <div class="tabela-rolagem alta"><table>
                    <thead><tr>
                        <th>Oportunidade</th><th class="opcional">Empresa</th><th>${status === 'ABERTA' ? 'Etapa' : 'Situação'}</th>
                        <th class="num">Valor</th><th class="opcional">Responsável</th>
                        <th class="opcional">${status === 'ABERTA' ? 'Previsão' : 'Fechada em'}</th>
                    </tr></thead>
                    <tbody>${r.itens.map(o => html`
                        <tr>
                            <td><a class="forte" href="#/oportunidade/${o.id}">${o.titulo}</a></td>
                            <td class="opcional">${o.organizacao?.nome || html`<span class="suave">—</span>`}</td>
                            <td>${o.status === 'ABERTA' ? o.etapa.nome : seloStatus(o.status)}</td>
                            <td class="num">${reais(o.valor)}</td>
                            <td class="opcional">${o.responsavel.nome}</td>
                            <td class="opcional">${o.status === 'ABERTA'
                                ? html`<span class="${o.previsaoVencida ? 'selo vermelho' : ''}">${data(o.previsaoFechamento)}</span>`
                                : data(o.fechadaEm)}</td>
                        </tr>`)}
                    </tbody>
                </table></div>
                ${paginacao(r)}` : html`
                <div class="vazio"><strong>Nenhuma oportunidade aqui</strong>${estado.q ? 'Tente outra busca.' : 'Crie uma nova pelo botão acima.'}</div>`}
        </div>`);

    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => {
        estado.pagina = 0; ctx.ir('oportunidades/' + b.dataset.aba);
    }));
    let t;
    el.querySelector('[data-busca-lista]').addEventListener('input', e => {
        clearTimeout(t);
        t = setTimeout(async () => {
            estado.q = e.target.value; estado.pagina = 0;
            await tela(el, ctx);
            const campo = el.querySelector('[data-busca-lista]');
            campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length);
        }, 300);
    });
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { estado.pagina = Number(b.dataset.pagina); tela(el, ctx); }));
    filtro.ligar(el);
    el.querySelector('[data-nova]').addEventListener('click', async () => {
        const op = await formOportunidade(ctx);
        if (op) ctx.ir('oportunidade/' + op.id);
    });
}
