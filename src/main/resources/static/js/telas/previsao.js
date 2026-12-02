// Visão Geral > Previsão: forecast do mês por vendedor. O vendedor classifica cada oportunidade
// (Compromisso, Melhor caso, Pipeline, Fora da previsão); previsão = ganho + compromisso. O gestor
// pode ajustar o número de cada vendedor, e o ajuste vale no total.
import { api } from '../api.js';
import { html, montar, aviso, modal, aoEnviar } from '../ui.js';
import { reais, data, filtroResponsavel, lerValor, valorParaInput } from '../comum.js';

const CATEGORIAS = { COMPROMISSO: 'Compromisso', MELHOR_CASO: 'Melhor caso', PIPELINE: 'Pipeline', OMITIDA: 'Fora da previsão' };
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const estado = { mes: mesAtual(), resp: null };
const nomeMes = m => { const [a, n] = m.split('-').map(Number); return new Date(a, n - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' }); };
const somar = (m, n) => { const [a, x] = m.split('-').map(Number); const d = new Date(a, x - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };

export async function tela(el, ctx, abas) {
    const [p, filtro] = await Promise.all([
        api.get(`/api/previsao?mes=${estado.mes}${estado.resp ? '&responsavelId=' + estado.resp : ''}`),
        filtroResponsavel(ctx, estado.resp, v => { estado.resp = v; tela(el, ctx, abas); }),
    ]);
    const t = p.total;
    const pct = v => (v == null ? '—' : v + '%');

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Visão Geral</h1>
                <p class="suave">Previsão de vendas de <strong>${nomeMes(p.mes)}</strong>: o que já foi ganho mais o que cada vendedor se compromete a fechar.</p></div>
            <div class="barra-filtros" style="margin:0">
                <div class="periodo" role="group" aria-label="Mês">
                    <button type="button" data-mes="-1" aria-label="Mês anterior">‹</button>
                    <button type="button" data-mes="0" aria-pressed="${p.mes === mesAtual()}">Este mês</button>
                    <button type="button" data-mes="1" aria-label="Próximo mês">›</button>
                </div>
                ${filtro.html}
            </div>
        </div>
        ${abas}
        <div class="indicadores">
            <div class="cartao indicador"><div class="rotulo-ind">Previsão</div><div class="valor">${reais(t.previsaoFinal)}</div>
                <div class="detalhe">${t.meta ? pct(t.pctMeta) + ' da meta de ' + reais(t.meta) : 'sem meta cadastrada'}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Já ganho</div><div class="valor">${reais(t.ganho)}</div><div class="detalhe">vendas fechadas no mês</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Compromisso</div><div class="valor">${reais(t.compromisso)}</div><div class="detalhe">o vendedor garante</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Melhor caso</div><div class="valor">${reais(Number(t.previsao) + Number(t.melhorCaso))}</div>
                <div class="detalhe">se o "melhor caso" também fechar</div></div>
        </div>
        <section class="cartao" style="padding:8px 12px">
            <div class="tabela-rolagem"><table class="tabela-previsao">
                <thead><tr><th>Vendedor</th><th class="num">Meta</th><th class="num">Ganho</th><th class="num">Compromisso</th>
                    <th class="num opcional">Melhor caso</th><th class="num opcional">Pipeline</th><th class="num">Previsão</th><th class="num">% meta</th>
                    ${p.podeAjustar ? html`<th></th>` : ''}</tr></thead>
                <tbody>${p.vendedores.map(l => html`<tr>
                    <td><strong>${l.vendedor.nome}</strong><div class="suave pequeno">${l.abertas} oportunidade(s) no mês</div></td>
                    <td class="num">${l.meta != null ? reais(l.meta) : html`<span class="suave">—</span>`}</td>
                    <td class="num">${reais(l.ganho)}</td><td class="num">${reais(l.compromisso)}</td>
                    <td class="num opcional">${reais(l.melhorCaso)}</td><td class="num opcional">${reais(l.pipeline)}</td>
                    <td class="num"><strong>${reais(l.previsaoFinal)}</strong>
                        ${l.ajuste != null ? html`<div class="pequeno ajuste" title="${l.observacaoAjuste || ''}">ajustado por ${l.ajustadoPor?.nome || 'gestor'} · calculado ${reais(l.previsao)}</div>` : ''}</td>
                    <td class="num">${pct(l.pctMeta)}</td>
                    ${p.podeAjustar ? html`<td><button class="botao secundario mini" type="button" data-ajustar="${l.vendedor.id}">Ajustar</button></td>` : ''}
                </tr>`)}
                <tr class="total"><td>Total</td><td class="num">${t.meta != null ? reais(t.meta) : '—'}</td><td class="num">${reais(t.ganho)}</td>
                    <td class="num">${reais(t.compromisso)}</td><td class="num opcional">${reais(t.melhorCaso)}</td><td class="num opcional">${reais(t.pipeline)}</td>
                    <td class="num">${reais(t.previsaoFinal)}</td><td class="num">${pct(t.pctMeta)}</td>${p.podeAjustar ? html`<td></td>` : ''}</tr>
                </tbody>
            </table></div>
            <p class="suave pequeno" style="margin:8px 12px">Previsão = ganho no mês + compromisso. Contam as oportunidades abertas com previsão de fechamento no mês${p.mes === mesAtual() ? ' (e as vencidas, que ainda são esperadas agora)' : ''}.
                ${p.semPrevisao ? html`<strong>${p.semPrevisao}</strong> oportunidade(s) aberta(s) estão sem data de previsão e não entram.` : ''}</p>
        </section>
        <section class="cartao">
            <h2>Oportunidades do mês</h2>
            ${p.oportunidades.length ? html`<div class="tabela-rolagem"><table>
                <thead><tr><th>Oportunidade</th><th class="opcional">Responsável</th><th>Previsão</th><th class="num">Valor</th><th>Categoria</th></tr></thead>
                <tbody>${p.oportunidades.map(o => html`<tr>
                    <td><a href="#/oportunidade/${o.id}">${o.titulo}</a><div class="suave pequeno">${o.organizacao ? o.organizacao.nome + ' · ' : ''}${o.etapa.nome}</div></td>
                    <td class="opcional">${o.responsavel.nome}</td>
                    <td class="${o.previsaoVencida ? 'atrasada' : ''}">${data(o.previsaoFechamento)}</td>
                    <td class="num">${reais(o.valor)}</td>
                    <td><select data-cat="${o.id}" aria-label="Categoria de ${o.titulo}" class="cat-${o.categoria}">
                        ${Object.entries(CATEGORIAS).map(([k, n]) => html`<option value="${k}" ${k === o.categoria ? 'selected' : ''}>${n}</option>`)}</select></td>
                </tr>`)}</tbody></table></div>`
                : html`<p class="suave">Nenhuma oportunidade aberta com previsão de fechamento neste mês.</p>`}
        </section>`);

    const recarregar = () => tela(el, ctx, abas);
    filtro.ligar(el);
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('visao-geral/' + b.dataset.aba)));
    el.querySelectorAll('[data-mes]').forEach(b => b.addEventListener('click', () => {
        const n = Number(b.dataset.mes);
        estado.mes = n === 0 ? mesAtual() : somar(estado.mes, n);
        recarregar();
    }));
    el.querySelectorAll('[data-cat]').forEach(s => s.addEventListener('change', async () => {
        try { await api.put(`/api/oportunidades/${s.dataset.cat}/categoria`, { categoria: s.value }); aviso('Categoria atualizada.'); }
        catch (e) { aviso(e.message, 'erro'); }
        recarregar();
    }));
    el.querySelectorAll('[data-ajustar]').forEach(b => b.addEventListener('click', async () => {
        const l = p.vendedores.find(x => String(x.vendedor.id) === b.dataset.ajustar);
        if (await formAjuste(p.mes, l)) recarregar();
    }));
}

function formAjuste(mes, l) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Ajustar previsão · ${l.vendedor.nome}</h2>
            <p class="suave">Calculado: ${reais(l.previsao)} (ganho ${reais(l.ganho)} + compromisso ${reais(l.compromisso)}).
                O ajuste substitui o calculado no total do mês.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="aj-valor">Previsão que você acredita (R$)</label>
                    <input id="aj-valor" name="valor" inputmode="decimal" value="${valorParaInput(l.ajuste)}" placeholder="${valorParaInput(l.previsao)}"></div>
                <div class="campo"><label for="aj-obs">Por quê?</label>
                    <input id="aj-obs" name="observacao" maxlength="300" value="${l.observacaoAjuste || ''}" placeholder="Ex.: o Hotel Azul deve escorregar para o mês que vem"></div>
                <div class="botoes">
                    ${l.ajuste != null ? html`<button class="botao secundario" type="button" data-remover>Voltar ao calculado</button>` : ''}
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar ajuste</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        el.querySelector('[data-remover]')?.addEventListener('click', async () => {
            try { await api.put(`/api/previsao/${mes}/ajustes/${l.vendedor.id}`, { valor: null }); fechar(); aviso('Ajuste removido.'); resolve(true); }
            catch (e) { aviso(e.message, 'erro'); }
        });
        aoEnviar(el.querySelector('form'), async d => {
            const valor = lerValor(d.valor);
            if (valor == null) throw new Error('Informe o valor do ajuste.');
            await api.put(`/api/previsao/${mes}/ajustes/${l.vendedor.id}`, { valor, observacao: d.observacao });
            fechar();
            aviso('Previsão ajustada.');
            resolve(true);
        });
    });
}
