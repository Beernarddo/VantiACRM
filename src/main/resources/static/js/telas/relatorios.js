// Relatório de vendas num período: indicadores, gráficos (opcionais), tabela ordenável
// agrupada por vendedor, origem, produto ou tipo, e motivos de perda.
// O que a pessoa escolhe (agrupar, ordem, gráficos) fica guardado no navegador.
import { api } from '../api.js';
import { html, montar, aviso } from '../ui.js';
import { temModulo, campoOp } from '../perfil.js';
import { reais, reaisCurto, data, barras } from '../comum.js';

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

// ---------- preferências da pessoa ----------
const CHAVE = 'vantia.relatorios';
const PADRAO = {
    agrupar: 'vendedor', ordem: { col: 'valorGanho', dir: 'desc' }, graficos: true,
    gInd: 'valorGanho', gOrdem: 'desc', gQtd: '10', eInd: 'valorGanho', eTipo: 'linha',
    mOrdem: { col: 'quantidade', dir: 'desc' },
};
const pref = (() => {
    try { return { ...PADRAO, ...JSON.parse(localStorage.getItem(CHAVE) || '{}') }; } catch { return { ...PADRAO }; }
})();
const guardar = () => { try { localStorage.setItem(CHAVE, JSON.stringify(pref)); } catch { /* sem armazenamento: vale só agora */ } };

// ---------- colunas e formatos ----------
const pct = v => (v == null ? '—' : v + '%');
const COLUNAS = [
    { k: 'criadas', nome: 'Criadas', fmt: String },
    { k: 'ganhas', nome: 'Ganhas', fmt: String },
    { k: 'valorGanho', nome: 'Valor ganho', fmt: reais, curto: reaisCurto },
    { k: 'perdidas', nome: 'Perdidas', fmt: String },
    { k: 'conversao', nome: 'Conversão', fmt: pct },
    { k: 'ticketMedio', nome: 'Ticket médio', fmt: reais, curto: reaisCurto, opcional: true },
    { k: 'atividades', nome: 'Atividades', fmt: String, opcional: true, soVendedor: true },
    { k: 'ligacoes', nome: 'Ligações', fmt: String, opcional: true, soVendedor: true },
];
const COMPACTO = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', notation: 'compact', maximumFractionDigits: 1 });
const SERIES = {
    valorGanho: ['Valor ganho', reais, v => COMPACTO.format(v)],
    ganhas: ['Ganhas', String, String],
    criadas: ['Criadas', String, String],
    perdidas: ['Perdidas', String, String],
};
const TRECHO = { DIA: 'dia', SEMANA: 'semana', MES: 'mês' };

function grupos() {
    const g = { vendedor: ['Vendedor', 'vendedores'], origem: ['Origem', 'porOrigem'] };
    if (campoOp('produto').visivel) g.produto = [campoOp('produto').rotulo, 'porProduto'];
    if (campoOp('tipo').visivel) g.tipo = [campoOp('tipo').rotulo, 'porTipo'];
    return g;
}

/** Ordena sem mexer na lista original. Quem não tem valor (conversão "—") vai sempre para o fim. */
function ordenar(linhas, { col, dir }, nomeDe = l => l.vendedor.nome) {
    const s = dir === 'asc' ? 1 : -1;
    const val = l => (col === 'nome' ? nomeDe(l) : l[col]);
    return [...linhas].sort((a, b) => {
        const x = val(a), y = val(b);
        if (x == null || y == null) return (x == null) - (y == null);
        if (col === 'nome') return s * x.localeCompare(y, 'pt-BR');
        return s * (Number(x) - Number(y)) || nomeDe(a).localeCompare(nomeDe(b), 'pt-BR');
    });
}

const th = (k, nome, ordem, classe = '') => html`
    <th class="${classe}" aria-sort="${ordem.col === k ? (ordem.dir === 'asc' ? 'ascending' : 'descending') : 'none'}">
        <button type="button" class="ordenar" data-ordem="${k}" title="Ordenar por ${nome}">${nome}<span aria-hidden="true">${ordem.col === k ? (ordem.dir === 'asc' ? ' ▲' : ' ▼') : ''}</span></button>
    </th>`;

const opcoes = (mapa, atual) => Object.entries(mapa).map(([k, nome]) => html`<option value="${k}" ${k === atual ? 'selected' : ''}>${nome}</option>`);
const seletor = (rotulo, chave, mapa) => html`
    <label class="filtro-inline"><span class="suave pequeno">${rotulo}</span>
        <select data-pref="${chave}">${opcoes(mapa, pref[chave])}</select></label>`;

export const abasRelatorio = aba => html`
    <div class="abas" role="tablist">
        <button role="tab" type="button" aria-selected="${aba === 'vendas'}" data-rel="">Vendas por vendedor</button>
        ${temModulo('previsao') ? html`<button role="tab" type="button" aria-selected="${aba === 'inspecao'}" data-rel="inspecao">Inspeção do pipeline</button>` : ''}
    </div>`;

export async function tela(el, ctx) {
    if (ctx.params[0] === 'inspecao' && temModulo('previsao')) return (await import('./inspecao.js?v=1')).tela(el, ctx);
    const P = periodos();
    if (estado.periodo !== 'outro') [, estado.de, estado.ate] = P[estado.periodo].map((v, i) => (i ? iso(v) : v));
    const r = await api.get(`/api/relatorios/vendas?de=${estado.de}&ate=${estado.ate}`);
    pintar(el, ctx, r, P);
}

let observador = null;

/** Desenha tudo a partir do relatório já carregado (trocar ordem ou gráfico não vai ao servidor). */
function pintar(el, ctx, r, P) {
    const G = grupos();
    if (!G[pref.agrupar]) pref.agrupar = 'vendedor';
    const [rotuloGrupo, campoGrupo] = G[pref.agrupar];
    const porVendedor = pref.agrupar === 'vendedor';
    const cols = COLUNAS.filter(c => porVendedor || !c.soVendedor);
    if (pref.ordem.col !== 'nome' && !cols.some(c => c.k === pref.ordem.col)) pref.ordem = { ...PADRAO.ordem };
    if (!cols.some(c => c.k === pref.gInd)) pref.gInd = PADRAO.gInd;
    if (!SERIES[pref.eInd]) pref.eInd = PADRAO.eInd;
    const linhas = ordenar(r[campoGrupo] || [], pref.ordem);
    const T = r.total;

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Relatórios</h1><p class="suave">Vendas de ${data(r.de)} a ${data(r.ate)}</p></div>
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
            ${seletor('Agrupar por', 'agrupar', Object.fromEntries(Object.entries(G).map(([k, [nome]]) => [k, nome])))}
            <label class="filtro-inline"><input type="checkbox" data-pref="graficos" ${pref.graficos ? 'checked' : ''}> Mostrar gráficos</label>
            <button class="botao secundario mini empurra" type="button" data-csv>Baixar planilha (CSV)</button>
        </div>

        <div class="indicadores cinco">
            ${indicador('Criadas', T.criadas, 'oportunidades novas')}
            ${indicador('Ganhas', T.ganhas, `${T.perdidas} perdida(s)`)}
            ${indicador('Valor ganho', reaisCurto(T.valorGanho), 'fechado no período', true)}
            ${indicador('Conversão', pct(T.conversao), 'ganhas ÷ fechadas')}
            ${indicador('Ticket médio', reaisCurto(T.ticketMedio), 'por venda ganha')}
        </div>

        ${pref.graficos ? graficos(r, linhas, cols, rotuloGrupo) : ''}

        <section class="cartao" style="padding:8px 12px">
            <div class="tabela-rolagem alta"><table data-tab="ordem">
                <thead><tr>
                    ${th('nome', rotuloGrupo, pref.ordem)}
                    ${cols.map(c => th(c.k, c.nome, pref.ordem, 'num' + (c.opcional ? ' opcional' : '')))}
                </tr></thead>
                <tbody>
                    ${linhas.map(l => linha(l, cols))}
                    ${linha(T, cols, true)}
                </tbody>
            </table></div>
            <p class="suave pequeno" style="margin:8px 12px">Clique no título de uma coluna para ordenar. Conversão = ganhas ÷ (ganhas + perdidas) fechadas no período.${porVendedor ? ' Atividades = concluídas no período.' : ''}</p>
        </section>

        <section class="cartao">
            <h2>Motivos de perda</h2>
            ${r.motivosPerda.length ? html`
                <div class="tabela-rolagem"><table data-tab="mOrdem">
                    <thead><tr>${th('nome', 'Motivo', pref.mOrdem)}${th('quantidade', 'Oportunidades', pref.mOrdem, 'num')}
                        <th class="opcional">% das perdas</th>${th('valor', 'Valor perdido', pref.mOrdem, 'num')}</tr></thead>
                    <tbody>${(() => {
                        const total = r.motivosPerda.reduce((s, m) => s + m.quantidade, 0) || 1;
                        return ordenar(r.motivosPerda, pref.mOrdem, m => m.motivo).map(m => {
                            const p = Math.round(100 * m.quantidade / total);
                            return html`<tr><td>${m.motivo}</td><td class="num">${m.quantidade}</td>
                                <td class="opcional"><div class="barra-pct"><div class="trilha-pct"><span style="width:${p}%"></span></div><em>${p}%</em></div></td>
                                <td class="num">${reais(m.valor)}</td></tr>`;
                        });
                    })()}</tbody>
                </table></div>` : html`<p class="suave">Nenhuma oportunidade perdida no período.</p>`}
        </section>`);

    observador?.disconnect();
    const caixa = el.querySelector('[data-evolucao]');
    if (caixa) {
        desenharEvolucao(caixa, r);
        let largura = caixa.clientWidth;
        observador = new ResizeObserver(() => {
            if (!caixa.isConnected) return observador.disconnect();
            if (caixa.clientWidth !== largura) { largura = caixa.clientWidth; desenharEvolucao(caixa, r); }
        });
        observador.observe(caixa);
    }

    const repintar = foco => { guardar(); pintar(el, ctx, r, P); el.querySelector(foco)?.focus({ preventScroll: true }); };
    el.querySelectorAll('[data-rel]').forEach(b => b.addEventListener('click', () => ctx.ir('relatorios' + (b.dataset.rel ? '/' + b.dataset.rel : ''))));
    el.querySelector('[data-periodo]').addEventListener('change', e => { estado.periodo = e.target.value; tela(el, ctx).catch(er => aviso(er.message, 'erro')); });
    el.querySelector('[data-aplicar]')?.addEventListener('click', () => {
        const de = el.querySelector('[data-de]').value, ate = el.querySelector('[data-ate]').value;
        if (!de || !ate) return aviso('Escolha as duas datas.', 'erro');
        estado.de = de; estado.ate = ate;
        tela(el, ctx).catch(e => aviso(e.message, 'erro'));
    });
    el.querySelectorAll('[data-pref]').forEach(c => c.addEventListener('change', () => {
        pref[c.dataset.pref] = c.type === 'checkbox' ? c.checked : c.value;
        repintar(`[data-pref="${c.dataset.pref}"]`);
    }));
    el.querySelectorAll('[data-ordem]').forEach(b => b.addEventListener('click', () => {
        const qual = b.closest('[data-tab]').dataset.tab, col = b.dataset.ordem, atual = pref[qual];
        pref[qual] = atual.col === col ? { col, dir: atual.dir === 'asc' ? 'desc' : 'asc' } : { col, dir: col === 'nome' ? 'asc' : 'desc' };
        repintar(`[data-tab="${qual}"] [data-ordem="${col}"]`);
    }));
    el.querySelector('[data-csv]').addEventListener('click', () => baixarCsv(r, linhas, cols, rotuloGrupo));
}

const indicador = (rotulo, valor, detalhe, destaque = false) => html`
    <div class="cartao indicador ${destaque ? 'destaque' : ''}"><div class="rotulo-ind">${rotulo}</div><div class="valor">${valor}</div><div class="detalhe">${detalhe}</div></div>`;

function linha(l, cols, total = false) {
    const Tag = total ? 'strong' : 'span';
    const c = v => html`<${Tag}>${v}</${Tag}>`;
    return html`
        <tr ${total ? html`style="background:var(--nevoa)"` : ''}>
            <td>${c(l.vendedor.nome)}</td>
            ${cols.map(col => html`<td class="num ${col.opcional ? 'opcional' : ''}">${c(col.fmt(l[col.k]))}</td>`)}
        </tr>`;
}

// ---------- gráficos ----------
function graficos(r, linhas, cols, rotuloGrupo) {
    const ind = cols.find(c => c.k === pref.gInd);
    const ordem = pref.gOrdem === 'nome' ? { col: 'nome', dir: 'asc' } : { col: ind.k, dir: pref.gOrdem };
    const todas = ordenar(linhas, ordem);
    const mostradas = pref.gQtd === 'todos' ? todas : todas.slice(0, Number(pref.gQtd));
    const [nomeSerie] = SERIES[pref.eInd];
    const temMovimento = r.evolucao.some(p => Number(p[pref.eInd]) > 0);
    return html`
        <div class="grade-2 secoes" style="align-items:start">
            <section class="cartao">
                <h2>${ind.nome} por ${rotuloGrupo.toLowerCase()}</h2>
                <div class="controles-grafico">
                    ${seletor('Indicador', 'gInd', Object.fromEntries(cols.map(c => [c.k, c.nome])))}
                    ${seletor('Ordem', 'gOrdem', { desc: 'Maior primeiro', asc: 'Menor primeiro', nome: 'Nome (A–Z)' })}
                    ${seletor('Mostrar', 'gQtd', { 5: '5', 10: '10', 20: '20', todos: 'Todos' })}
                </div>
                ${barras(mostradas.map(l => ({
                    rotulo: l.vendedor.nome, valor: Number(l[ind.k] || 0), texto: (ind.curto || ind.fmt)(l[ind.k]),
                    dica: `${l.vendedor.nome}: ${ind.fmt(l[ind.k])}`,
                })), { vazio: 'Sem dados no período.' })}
                ${mostradas.length < todas.length ? html`<p class="suave pequeno" style="margin:12px 0 0">Mostrando ${mostradas.length} de ${todas.length}.</p>` : ''}
            </section>
            <section class="cartao">
                <h2>${nomeSerie} por ${TRECHO[r.agrupamento]}</h2>
                <div class="controles-grafico">
                    ${seletor('Indicador', 'eInd', Object.fromEntries(Object.entries(SERIES).map(([k, [nome]]) => [k, nome])))}
                    ${seletor('Tipo', 'eTipo', { linha: 'Linha', colunas: 'Colunas' })}
                </div>
                ${temMovimento ? html`<div class="grafico-evolucao" data-evolucao></div>` : html`<p class="suave">Sem movimento no período.</p>`}
                <details class="ver-numeros"><summary>Ver números</summary>
                    <div class="tabela-rolagem"><table>
                        <thead><tr><th>${TRECHO[r.agrupamento]}</th><th class="num">Criadas</th><th class="num">Ganhas</th><th class="num">Perdidas</th><th class="num">Valor ganho</th></tr></thead>
                        <tbody>${r.evolucao.map(p => html`<tr><td>${rotuloTrecho(p.inicio, r.agrupamento, true)}</td>
                            <td class="num">${p.criadas}</td><td class="num">${p.ganhas}</td><td class="num">${p.perdidas}</td><td class="num">${reais(p.valorGanho)}</td></tr>`)}</tbody>
                    </table></div>
                </details>
            </section>
        </div>`;
}

function rotuloTrecho(dia, agrupamento, longo = false) {
    const d = new Date(dia + 'T00:00:00');
    if (agrupamento === 'MES') return d.toLocaleDateString('pt-BR', longo ? { month: 'long', year: 'numeric' } : { month: 'short', year: '2-digit' });
    if (!longo) return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
    return agrupamento === 'SEMANA' ? 'Semana de ' + data(dia) : data(dia);
}

/** Topo e passo "redondos" para o eixo (4 divisões, mais ou menos). */
function escala(max, inteiro) {
    const bruto = max / 4, pot = 10 ** Math.floor(Math.log10(bruto));
    let passo = [1, 2, 2.5, 5, 10].map(m => m * pot).find(p => p >= bruto);
    if (inteiro) passo = Math.max(1, Math.ceil(passo));
    return { passo, topo: Math.ceil(max / passo - 1e-9) * passo };
}

/** Linha ou colunas de uma série só, em SVG, na largura da caixa. Passar o mouse (ou as setas) mostra os números. */
function desenharEvolucao(caixa, r) {
    const pts = r.evolucao, k = pref.eInd, [nome, , curto] = SERIES[k];
    const vals = pts.map(p => Number(p[k]));
    const n = pts.length, colunas = pref.eTipo === 'colunas';
    const L = Math.max(caixa.clientWidth, 260), A = 240, m = { e: 58, d: 20, t: 12, b: 26 };
    const larg = L - m.e - m.d, alt = A - m.t - m.b, base = m.t + alt;
    const { passo, topo } = escala(Math.max(...vals), k !== 'valorGanho');
    const banda = larg / n;
    const x = i => m.e + (colunas || n === 1 ? banda * (i + .5) : larg * i / (n - 1));
    const y = v => base - alt * v / topo;
    const f = v => v.toFixed(1);

    let svg = '';
    for (let t = 0; t <= topo + 1e-9; t += passo) {
        svg += `<line class="grade${t === 0 ? ' base' : ''}" x1="${m.e}" x2="${L - m.d}" y1="${f(y(t))}" y2="${f(y(t))}"/>`
            + `<text x="${m.e - 8}" y="${f(y(t) + 4)}" text-anchor="end">${curto(t)}</text>`;
    }
    const cada = Math.ceil(n / Math.max(1, Math.floor(larg / 60)));
    pts.forEach((p, i) => {
        if (i % cada === 0) svg += `<text x="${f(x(i))}" y="${A - 6}" text-anchor="middle">${rotuloTrecho(p.inicio, r.agrupamento)}</text>`;
    });
    if (colunas) {
        const w = Math.min(24, Math.max(2, banda - 2));
        vals.forEach((v, i) => {
            if (v <= 0) return;
            const x0 = x(i) - w / 2, x1 = x0 + w, y0 = y(v), c = Math.min(4, w / 2, base - y0);
            svg += `<path class="col" data-i="${i}" d="M${f(x0)},${base}V${f(y0 + c)}Q${f(x0)},${f(y0)} ${f(x0 + c)},${f(y0)}H${f(x1 - c)}Q${f(x1)},${f(y0)} ${f(x1)},${f(y0 + c)}V${base}Z"/>`;
        });
    } else {
        const caminho = vals.map((v, i) => `${i ? 'L' : 'M'}${f(x(i))},${f(y(v))}`).join('');
        if (n > 1) svg += `<path class="area" d="${caminho}L${f(x(n - 1))},${base}L${f(x(0))},${base}Z"/><path class="serie" d="${caminho}"/>`;
        if (n <= 31) vals.forEach((v, i) => { svg += `<circle class="ponto" cx="${f(x(i))}" cy="${f(y(v))}" r="4"/>`; });
        svg += `<line class="mira" y1="${m.t}" y2="${base}" hidden/><circle class="ponto foco" r="5" hidden/>`;
    }
    caixa.innerHTML = `<svg width="${L}" height="${A}" viewBox="0 0 ${L} ${A}" tabindex="0" role="img">${svg}</svg><div class="dica-grafico" hidden></div>`;

    const desenho = caixa.querySelector('svg'), dica = caixa.querySelector('.dica-grafico');
    desenho.setAttribute('aria-label', `${nome} por ${TRECHO[r.agrupamento]}, de ${data(r.de)} a ${data(r.ate)}. Use as setas para percorrer.`);
    const mira = desenho.querySelector('.mira'), foco = desenho.querySelector('.foco');
    let atual = -1;

    function mostrar(i) {
        atual = Math.max(0, Math.min(n - 1, i));
        const p = pts[atual];
        dica.replaceChildren();
        const quando = document.createElement('div');
        quando.className = 'quando';
        quando.textContent = rotuloTrecho(p.inicio, r.agrupamento, true);
        dica.append(quando);
        for (const [chave, [rotulo, fmt]] of Object.entries(SERIES)) {
            const lin = document.createElement('div'), valor = document.createElement('b');
            lin.className = 'lin' + (chave === k ? ' sel' : '');
            lin.textContent = rotulo;
            valor.textContent = fmt(p[chave]);
            lin.append(valor);
            dica.append(lin);
        }
        dica.hidden = false;
        const px = x(atual), lado = dica.offsetWidth;
        dica.style.left = (px + 14 + lado > L ? Math.max(0, px - 14 - lado) : px + 14) + 'px';
        if (colunas) desenho.querySelectorAll('.col').forEach(c => c.classList.toggle('ativa', Number(c.dataset.i) === atual));
        else {
            mira.setAttribute('x1', f(px)); mira.setAttribute('x2', f(px)); mira.removeAttribute('hidden');
            foco.setAttribute('cx', f(px)); foco.setAttribute('cy', f(y(vals[atual]))); foco.removeAttribute('hidden');
        }
    }
    function esconder() {
        dica.hidden = true;
        mira?.setAttribute('hidden', ''); foco?.setAttribute('hidden', '');
        desenho.querySelectorAll('.col.ativa').forEach(c => c.classList.remove('ativa'));
    }
    desenho.addEventListener('pointermove', e => {
        const px = e.clientX - desenho.getBoundingClientRect().left;
        mostrar(colunas || n === 1 ? Math.floor((px - m.e) / banda) : Math.round((px - m.e) / (larg / (n - 1))));
    });
    desenho.addEventListener('pointerleave', () => { if (document.activeElement !== desenho) esconder(); });
    desenho.addEventListener('focus', () => mostrar(atual < 0 ? n - 1 : atual));
    desenho.addEventListener('blur', esconder);
    desenho.addEventListener('keydown', e => {
        const passoTecla = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
        if (passoTecla) { e.preventDefault(); mostrar(atual + passoTecla); }
        else if (e.key === 'Home') { e.preventDefault(); mostrar(0); }
        else if (e.key === 'End') { e.preventDefault(); mostrar(n - 1); }
    });
}

// ---------- planilha ----------
/** CSV com ";" e vírgula decimal (abre direto no Excel em português), na ordem que está na tela. */
function baixarCsv(r, linhas, cols, rotuloGrupo) {
    const texto = v => {
        let t = String(v ?? '');
        if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;   // não deixa virar fórmula na planilha
        return /[";\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
    };
    const numero = v => (v == null ? '' : String(v).replace('.', ','));
    const emLinha = l => [texto(l.vendedor.nome), ...cols.map(c => numero(l[c.k]))].join(';');
    const csv = [[rotuloGrupo, ...cols.map(c => c.nome + (c.k === 'conversao' ? ' (%)' : ''))].map(texto).join(';'),
        ...linhas.map(emLinha), emLinha(r.total)].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }));
    a.download = `vendas-por-${pref.agrupar}-${r.de}-a-${r.ate}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
