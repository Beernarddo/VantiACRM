// Visão Geral > Prioridades do dia: "comece por estas". As oportunidades abertas que mais pedem
// atenção hoje, pontuadas por regras (chance, valor, previsão, tarefa atrasada, sem próxima tarefa,
// esfriando, nova sem contato), com o motivo de cada uma e atalhos para agir.
import { api } from '../api.js';
import { html, montar, aviso } from '../ui.js';
import { reais, iniciais, filtroResponsavel, formAtividade } from '../comum.js';

let filtroResp = null;

export async function tela(el, ctx, abas) {
    const url = '/api/oportunidades/prioridades' + (filtroResp ? '?responsavelId=' + filtroResp : '');
    const [lista, filtro] = await Promise.all([
        api.get(url),
        filtroResponsavel(ctx, filtroResp, v => { filtroResp = v; tela(el, ctx, abas); }),
    ]);

    montar(el, html`
        <div class="cabecalho">
            <div>
                <h1>Visão Geral</h1>
                <p class="suave">Comece o dia por estas: as oportunidades abertas que mais pedem atenção agora.</p>
            </div>
            <div class="barra-filtros" style="margin:0">${filtro.html}</div>
        </div>
        ${abas}
        <section class="cartao">
            ${lista.length ? html`<ol class="prioridades">${lista.map((p, i) => html`
                <li>
                    <span class="posicao" aria-label="Posição ${i + 1}">${i + 1}</span>
                    <div class="corpo">
                        <a href="#/oportunidade/${p.oportunidade.id}"><strong>${p.oportunidade.titulo}</strong></a>
                        <div class="suave pequeno">${p.oportunidade.organizacao ? p.oportunidade.organizacao.nome + ' · ' : ''}${p.oportunidade.etapa.nome}
                            · ${reais(p.oportunidade.valor)}</div>
                        <div class="motivos">${p.motivos.map(m => html`<span class="selo ${/vencida|atrasada/i.test(m) ? 'vermelho' : /Esfriando/.test(m) ? 'frio' : ''}">${m}</span>`)}</div>
                    </div>
                    <span class="avatar" title="${p.oportunidade.responsavel.nome}">${iniciais(p.oportunidade.responsavel.nome)}</span>
                    <button class="botao secundario mini" type="button" data-tarefa="${i}">+ Tarefa</button>
                </li>`)}</ol>
                <p class="suave pequeno" style="margin:12px 0 0">A ordem soma pontos por: chance da etapa, valor, previsão de fechamento vencida ou próxima,
                    tarefa atrasada ou sem próxima tarefa, negociação esfriando e oportunidade nova ainda sem contato.</p>`
                : html`<div class="vazio"><strong>Nada aberto</strong>Sem oportunidades abertas${filtroResp ? ' para este responsável' : ''}.</div>`}
        </section>`);

    filtro.ligar(el);
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('visao-geral/' + b.dataset.aba)));
    el.querySelectorAll('[data-tarefa]').forEach(b => b.addEventListener('click', async () => {
        const o = lista[Number(b.dataset.tarefa)].oportunidade;
        if (await formAtividade(ctx, { tipoInicial: 'TAREFA', vinculo: { oportunidadeId: o.id, rotulo: o.titulo } })) {
            aviso('Tarefa agendada.');
            tela(el, ctx, abas);
        }
    }));
}
