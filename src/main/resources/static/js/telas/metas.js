// Visão Geral > Metas: meta do mês por pessoa (valor e quantidade) e ranking do realizado.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso } from '../ui.js';
import { reais, lerValor, valorParaInput } from '../comum.js';

const estado = { mes: null };
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const nomeMes = m => { const [a, n] = m.split('-').map(Number); const s = new Date(a, n - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' }); return s[0].toUpperCase() + s.slice(1); };
const somar = (m, d) => { const [a, n] = m.split('-').map(Number); const x = new Date(a, n - 1 + d, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}`; };
const MEDALHA = { 1: '🥇', 2: '🥈', 3: '🥉' };

function barra(pct) {
    if (pct == null) return html`<span class="suave pequeno">sem meta</span>`;
    const cls = pct >= 100 ? 'ok' : pct >= 70 ? 'aviso' : 'baixo';
    return html`<div class="meta-barra ${cls}" role="img" aria-label="${pct}% da meta"><span style="width:${Math.min(pct, 100)}%"></span></div>
        <strong class="pequeno">${pct}%</strong>`;
}

export async function tela(el, ctx) {
    estado.mes = estado.mes || mesAtual();
    const r = await api.get('/api/metas?mes=' + estado.mes);
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <div class="periodo" role="group" aria-label="Mês">
                <button type="button" data-mes="-1" aria-label="Mês anterior">‹</button>
                <button type="button" aria-pressed="true">${nomeMes(r.mes)}</button>
                <button type="button" data-mes="1" aria-label="Próximo mês">›</button>
            </div>
            ${r.podeEditar ? html`<button class="botao" type="button" data-definir>Definir metas do mês</button>` : ''}
        </div>
        <div class="indicadores tres">
            <div class="cartao indicador"><div class="rotulo-ind">Meta da equipe</div><div class="valor">${reais(r.metaTotal)}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Vendido (ganho no mês)</div><div class="valor">${reais(r.ganhoTotal)}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Atingido</div><div class="valor">${r.pctTotal == null ? '—' : r.pctTotal + '%'}</div></div>
        </div>
        <section class="cartao" style="padding:8px 12px">
            <h2 style="margin:8px 4px">Ranking</h2>
            ${r.linhas.length ? html`<div class="tabela-rolagem"><table>
                <thead><tr><th>#</th><th>Pessoa</th><th class="num">Meta</th><th class="num">Vendido</th><th style="min-width:160px">Valor</th><th class="num opcional">Vendas</th><th class="opcional" style="min-width:140px">Quantidade</th></tr></thead>
                <tbody>${r.linhas.map(l => html`<tr class="${l.usuario.id === ctx.eu.usuario.id ? 'eu' : ''}">
                    <td>${MEDALHA[l.posicao] && l.valorGanho > 0 ? MEDALHA[l.posicao] : l.posicao + 'º'}</td>
                    <td><strong>${l.usuario.nome}</strong></td>
                    <td class="num">${l.metaValor != null ? reais(l.metaValor) : html`<span class="suave">—</span>`}</td>
                    <td class="num">${reais(l.valorGanho)}</td>
                    <td><div class="meta-linha">${barra(l.pctValor)}</div></td>
                    <td class="num opcional">${l.ganhas}${l.metaQuantidade ? html`<span class="suave"> / ${l.metaQuantidade}</span>` : ''}</td>
                    <td class="opcional"><div class="meta-linha">${barra(l.pctQuantidade)}</div></td>
                </tr>`)}</tbody></table></div>`
                : html`<div class="vazio"><strong>Ninguém no ranking</strong>Cadastre vendedores e gestores em Equipe.</div>`}
            <p class="suave pequeno" style="margin:8px 4px">Conta o valor das oportunidades ganhas no mês, pelo responsável.</p>
        </section>`);

    el.querySelectorAll('[data-mes]').forEach(b => b.addEventListener('click', () => { estado.mes = somar(estado.mes, Number(b.dataset.mes)); tela(el, ctx); }));
    el.querySelector('[data-definir]')?.addEventListener('click', async () => { if (await definir(r)) tela(el, ctx); });
}

function definir(r) {
    const linhas = [...r.linhas].sort((a, b) => a.usuario.nome.localeCompare(b.usuario.nome));
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Metas de ${nomeMes(r.mes)}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Pessoa</th><th>Meta em R$</th><th>Nº de vendas</th></tr></thead>
                    <tbody>${linhas.map(l => html`<tr>
                        <td>${l.usuario.nome}</td>
                        <td><input name="v${l.usuario.id}" inputmode="decimal" aria-label="Meta em reais de ${l.usuario.nome}" value="${valorParaInput(l.metaValor)}" style="width:130px"></td>
                        <td><input name="q${l.usuario.id}" type="number" min="0" aria-label="Meta de vendas de ${l.usuario.nome}" value="${l.metaQuantidade ?? ''}" style="width:90px"></td>
                    </tr>`)}</tbody></table></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar metas</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(el.querySelector('form'), async d => {
            await api.put('/api/metas/' + r.mes, linhas.map(l => ({
                usuarioId: l.usuario.id,
                metaValor: lerValor(d['v' + l.usuario.id]),
                metaQuantidade: d['q' + l.usuario.id] === '' ? null : Number(d['q' + l.usuario.id]),
            })));
            fechar();
            aviso('Metas salvas.');
            resolve(true);
        });
    });
}
