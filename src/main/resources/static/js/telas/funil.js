// Quadro do funil (kanban). Arraste o cartão para mudar de etapa.
import { api } from '../api.js';
import { html, montar, aviso } from '../ui.js';
import { reaisCurto, reais, iniciais, data, diasDesde, filtroResponsavel, formOportunidade } from '../comum.js';

let filtroResp = null;

export async function tela(el, ctx) {
    const url = '/api/oportunidades/quadro' + (filtroResp ? '?responsavelId=' + filtroResp : '');
    const [colunas, filtro] = await Promise.all([
        api.get(url),
        filtroResponsavel(ctx, filtroResp, v => { filtroResp = v; tela(el, ctx); }),
    ]);
    const total = colunas.reduce((s, c) => s + Number(c.total), 0);
    const qtd = colunas.reduce((s, c) => s + c.oportunidades.length, 0);

    montar(el, html`
        <div class="cabecalho">
            <div>
                <h1>Pipeline</h1>
                <p class="suave">${qtd} oportunidade(s) aberta(s) · ${reais(total)}</p>
            </div>
            <div class="barra-filtros" style="margin:0">
                ${filtro.html}
            </div>
        </div>
        <p class="suave pequeno" style="margin-top:-12px">
            <span class="so-computador">Arraste um cartão para outra coluna para mudar a etapa. Para criar, use <a href="#/crm/criar-oportunidade">CRM › Criar oportunidade</a>.</span>
            <span class="so-celular">Deslize para ver as etapas. Toque num cartão para abrir e mudar a etapa.</span>
        </p>
        <div class="quadro">
            ${colunas.map(c => html`
                <section class="coluna" data-etapa="${c.etapa.id}" aria-label="${c.etapa.nome}">
                    <header>
                        <h3><span>${c.etapa.nome}</span><span class="suave">${c.oportunidades.length}</span></h3>
                        <div class="total">${reaisCurto(c.total)} · chance ${c.etapa.probabilidade}%</div>
                    </header>
                    <div class="cartoes">
                        ${c.oportunidades.map(o => cartao(o))}
                    </div>
                </section>`)}
        </div>`);

    filtro.ligar(el);
    ligarArrastar(el, ctx, colunas);
}

function cartao(o) {
    const parada = diasDesde(o.etapaDesde);
    return html`
        <a class="cartao-op ${o.esfriando ? 'esfriando' : ''}" href="#/oportunidade/${o.id}" draggable="true" data-op="${o.id}" data-etapa-atual="${o.etapa.id}">
            <div class="titulo">${o.titulo}</div>
            ${o.organizacao ? html`<div class="org">${o.organizacao.nome}</div>` : ''}
            <div class="rodape">
                <span class="valor">${reaisCurto(o.valor)}</span>
                <span class="avatar" title="${o.responsavel.nome}">${iniciais(o.responsavel.nome)}</span>
            </div>
            ${o.previsaoVencida ? html`<div class="aviso-cartao vermelho">Previsão vencida (${data(o.previsaoFechamento)})</div>` : ''}
            ${o.esfriando ? html`<div class="aviso-cartao frio">Esfriando · ${o.diasSemAtividade} dias sem atividade</div>`
                : !o.previsaoVencida && parada >= 14 ? html`<div class="aviso-cartao">Parada há ${parada} dias nesta etapa</div>` : ''}
        </a>`;
}

function ligarArrastar(el, ctx, colunas) {
    let arrastado = null;
    el.querySelectorAll('.cartao-op').forEach(c => {
        c.addEventListener('dragstart', e => {
            arrastado = c;
            c.classList.add('arrastando');
            e.dataTransfer.effectAllowed = 'move';
            e.dataTransfer.setData('text/plain', c.dataset.op);
        });
        c.addEventListener('dragend', () => {
            c.classList.remove('arrastando');
            el.querySelectorAll('.coluna.alvo').forEach(x => x.classList.remove('alvo'));
        });
    });
    el.querySelectorAll('.coluna').forEach(col => {
        col.addEventListener('dragover', e => { if (arrastado) { e.preventDefault(); col.classList.add('alvo'); } });
        col.addEventListener('dragleave', e => { if (!col.contains(e.relatedTarget)) col.classList.remove('alvo'); });
        col.addEventListener('drop', async e => {
            e.preventDefault();
            col.classList.remove('alvo');
            const c = arrastado; arrastado = null;
            if (!c || c.dataset.etapaAtual === col.dataset.etapa) return;
            const origem = c.parentElement;
            col.querySelector('.cartoes').prepend(c); // move já, sem esperar o servidor
            try {
                await api.post(`/api/oportunidades/${c.dataset.op}/etapa`, { etapaId: Number(col.dataset.etapa) });
                aviso('Etapa atualizada.');
                tela(el, ctx); // recalcula totais
            } catch (err) {
                origem.prepend(c);
                aviso(err.message, 'erro');
                // Faltam campos obrigatórios da etapa: abre a edição já com a etapa nova escolhida.
                if (err.status === 422) {
                    const op = colunas.flatMap(x => x.oportunidades).find(x => String(x.id) === c.dataset.op);
                    if (op && await formOportunidade(ctx, { op, etapas: colunas.map(x => x.etapa), inicial: { etapaId: Number(col.dataset.etapa) } })) tela(el, ctx);
                }
            }
        });
    });
}
