// Agenda de atividades: atrasadas, hoje, próximas, sem prazo e concluídas.
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { itemAtividade, ligarAtividades, formAtividade, filtroResponsavel, paginacao } from '../comum.js';

const ABAS = {
    'atrasadas': 'Atrasadas', 'hoje': 'Hoje', 'proximas': 'Próximas', 'sem-prazo': 'Sem prazo', 'concluidas': 'Concluídas',
};
const estado = { resp: null, pagina: 0 };

export async function tela(el, ctx) {
    const aba = ABAS[ctx.params[0]] ? ctx.params[0] : 'hoje';
    const base = estado.resp ? `&responsavelId=${estado.resp}` : '';
    const [r, atrasadas, filtro] = await Promise.all([
        api.get(`/api/atividades?filtro=${aba}&pagina=${estado.pagina}${base}`),
        aba === 'atrasadas' ? null : api.get(`/api/atividades?filtro=atrasadas${base}`),
        filtroResponsavel(ctx, estado.resp, v => { estado.resp = v; estado.pagina = 0; tela(el, ctx); }),
    ]);
    const nAtrasadas = aba === 'atrasadas' ? r.total : atrasadas.total;

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Agenda</h1><p class="suave">Tarefas, ligações, reuniões e o que foi registrado.</p></div>
            <div class="acoes-ficha">
                <div class="periodo" role="group" aria-label="Visão">
                    <button type="button" data-calendario>Calendário</button>
                    <button type="button" aria-pressed="true">Lista</button>
                </div>
                <button class="botao" type="button" data-nova>Novo compromisso</button>
            </div>
        </div>
        <div class="abas" role="tablist">
            ${Object.entries(ABAS).map(([k, nome]) => html`
                <button role="tab" type="button" aria-selected="${k === aba}" data-aba="${k}">${nome}${k === 'atrasadas' && nAtrasadas
                    ? html`<span class="contador alerta">${nAtrasadas}</span>` : ''}</button>`)}
        </div>
        ${filtro.html.__seguro ? html`<div class="barra-filtros">${filtro.html}</div>` : ''}
        <div class="cartao" style="padding:4px 20px">
            ${r.itens.length
                ? html`<ul class="atividades">${r.itens.map(a => itemAtividade(a, { mostrarVinculo: true }))}</ul>${paginacao(r)}`
                : html`<div class="vazio"><strong>${aba === 'atrasadas' ? 'Nada atrasado' : 'Nada por aqui'}</strong>${
                    aba === 'hoje' ? 'Nenhuma atividade com prazo para hoje.' : ''}</div>`}
        </div>`);

    const recarregar = () => tela(el, ctx);
    el.querySelector('[data-calendario]').addEventListener('click', () => ctx.ir('agenda'));
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => { estado.pagina = 0; ctx.ir('agenda/' + b.dataset.aba); }));
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { estado.pagina = Number(b.dataset.pagina); recarregar(); }));
    filtro.ligar(el);
    ligarAtividades(el, ctx, r.itens, recarregar);
    el.querySelector('[data-nova]').addEventListener('click', async () => { if (await formAtividade(ctx)) recarregar(); });
}
