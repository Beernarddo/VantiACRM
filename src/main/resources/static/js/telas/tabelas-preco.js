// Portfólio > Tabelas de preço: tabelas livres (colunas e linhas que a empresa quiser), como uma
// planilha. Todos consultam; administrador e gestor montam. Dá para colar direto do Excel.
import { api } from '../api.js';
import { html, montar, aviso, dataHora } from '../ui.js';
import { reais, confirmar } from '../comum.js';

export const TIPOS = { TEXTO: 'Texto', MOEDA: 'R$', NUMERO: 'Número', PERCENTUAL: '%' };

/** "1.234,56", "1234.56", "R$ 99,90", "15%" -> número (ou null). Igual ao servidor. */
export function numero(v) {
    let s = String(v ?? '').replace('R$', '').replace('%', '').replace(/\s/g, '').trim();
    if (!s) return null;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    return Number.isFinite(n) ? n : null;
}

export function formatar(v, tipo) {
    if (v == null || v === '') return '';
    const n = numero(v);
    if (tipo === 'MOEDA' && n != null) return reais(n);
    if (tipo === 'PERCENTUAL' && n != null) return n.toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + '%';
    if (tipo === 'NUMERO' && n != null) return n.toLocaleString('pt-BR', { maximumFractionDigits: 4 });
    return String(v);
}

const abasPortfolio = () => html`
    <div class="abas" role="tablist">
        <button role="tab" type="button" aria-selected="false" data-ir="portfolio">Produtos</button>
        <button role="tab" type="button" aria-selected="true" data-ir="portfolio/tabelas">Tabelas de preço</button>
    </div>`;

const ligarAbas = (el, ctx) => el.querySelectorAll('[data-ir]').forEach(b => b.addEventListener('click', () => ctx.ir(b.dataset.ir)));

// ---------- lista ----------

export async function lista(el, ctx) {
    const tabelas = await api.get('/api/tabelas-preco');
    const gestao = ctx.eu.usuario.papel !== 'VENDEDOR';
    montar(el, html`
        <div class="cabecalho">
            <div><h1>Portfólio</h1><p class="suave">Tabelas de preço do jeito da sua empresa: as colunas e as linhas que você quiser.</p></div>
            ${gestao ? html`<button class="botao" type="button" data-nova>Nova tabela de preço</button>` : ''}
        </div>
        ${abasPortfolio()}
        ${tabelas.length ? html`<div class="grade-tabelas">${tabelas.map(t => html`
            <a class="cartao cartao-tabela" href="#/portfolio/tabela/${t.id}">
                <strong>${t.nome}</strong>
                ${t.descricao ? html`<span class="suave pequeno">${t.descricao}</span>` : ''}
                <span class="colunas-tabela">${t.colunas.slice(0, 6).map(c => html`<span class="selo">${c}</span>`)}${t.colunas.length > 6 ? html`<span class="suave pequeno">+${t.colunas.length - 6}</span>` : ''}</span>
                <span class="suave pequeno">${t.linhas} linha(s) · atualizada ${dataHora(t.atualizadoEm)}${t.atualizadoPor ? ' por ' + t.atualizadoPor.nome : ''}</span>
            </a>`)}</div>`
            : html`<section class="cartao"><div class="vazio"><strong>Nenhuma tabela de preço</strong>
                ${gestao ? 'Crie uma do zero ou cole a sua planilha do Excel: por exemplo Produto | Velocidade | Mensal 12m | Mensal 24m | Instalação.'
                    : 'Peça ao gestor para cadastrar as tabelas de preço.'}</div></section>`}`);
    ligarAbas(el, ctx);
    el.querySelector('[data-nova]')?.addEventListener('click', () => ctx.ir('portfolio/tabela/nova'));
}

// ---------- ver ----------

export async function detalhe(el, ctx, idTexto) {
    if (idTexto === 'nova') {
        return editor(el, ctx, { id: null, nome: '', descricao: '', colunas: [{ nome: 'Produto', tipo: 'TEXTO' }, { nome: 'Preço', tipo: 'MOEDA' }], linhas: [['', ''], ['', ''], ['', '']] });
    }
    const t = await api.get('/api/tabelas-preco/' + Number(idTexto));
    const estado = { q: '' };
    const desenhar = () => {
        const q = estado.q.trim().toLowerCase();
        const linhas = q ? t.linhas.filter(l => l.some(c => c.toLowerCase().includes(q))) : t.linhas;
        montar(el.querySelector('[data-grade]'), linhas.length ? html`
            <div class="tabela-rolagem alta"><table class="tabela-preco">
                <thead><tr>${t.colunas.map(c => html`<th class="${c.tipo === 'TEXTO' ? '' : 'num'}">${c.nome}</th>`)}</tr></thead>
                <tbody>${linhas.map(l => html`<tr>${t.colunas.map((c, i) => html`<td class="${c.tipo === 'TEXTO' ? '' : 'num'}">${formatar(l[i], c.tipo)}</td>`)}</tr>`)}</tbody>
            </table></div>
            <p class="suave pequeno" style="margin:8px 4px 0">${linhas.length} de ${t.linhas.length} linha(s)</p>`
            : html`<div class="vazio"><strong>${q ? 'Nada encontrado' : 'Tabela vazia'}</strong></div>`);
    };
    montar(el, html`
        <a class="voltar nao-imprimir" href="#/portfolio/tabelas">← Tabelas de preço</a>
        <div class="cabecalho">
            <div><h1>${t.nome}</h1>
                <p class="suave">${t.descricao ? t.descricao + ' · ' : ''}Atualizada ${dataHora(t.atualizadoEm)}${t.atualizadoPor ? ' por ' + t.atualizadoPor.nome : ''}</p></div>
            <div class="acoes-ficha nao-imprimir">
                ${t.podeEditar ? html`<button class="botao" type="button" data-editar>Editar</button>` : ''}
                <button class="botao secundario" type="button" data-csv>Baixar CSV</button>
                <button class="botao secundario" type="button" data-imprimir>Imprimir</button>
                ${t.podeEditar ? html`<button class="botao secundario" type="button" data-duplicar>Duplicar</button>
                    <button class="botao secundario" type="button" data-excluir>Excluir</button>` : ''}
            </div>
        </div>
        <section class="cartao" style="padding:12px">
            <input type="search" class="nao-imprimir" data-busca placeholder="Buscar nesta tabela" aria-label="Buscar nesta tabela" style="max-width:320px;margin-bottom:8px">
            <div data-grade></div>
        </section>`);
    desenhar();
    el.querySelector('[data-busca]').addEventListener('input', e => { estado.q = e.target.value; desenhar(); });
    el.querySelector('[data-csv]').addEventListener('click', () => baixarCsv(t));
    el.querySelector('[data-imprimir]').addEventListener('click', () => window.print());
    el.querySelector('[data-editar]')?.addEventListener('click', () => editor(el, ctx, t));
    el.querySelector('[data-duplicar]')?.addEventListener('click', async () => {
        try { const c = await api.post(`/api/tabelas-preco/${t.id}/duplicar`); aviso('Tabela duplicada.'); ctx.ir('portfolio/tabela/' + c.id); }
        catch (e) { aviso(e.message, 'erro'); }
    });
    el.querySelector('[data-excluir]')?.addEventListener('click', async () => {
        if (!await confirmar('Excluir tabela', `"${t.nome}" sai do Portfólio.`, 'Excluir', true)) return;
        try { await api.del('/api/tabelas-preco/' + t.id); aviso('Tabela excluída.'); ctx.ir('portfolio/tabelas'); }
        catch (e) { aviso(e.message, 'erro'); }
    });
}

function baixarCsv(t) {
    const cel = v => { const s = String(v ?? ''); return /[";\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const texto = [t.colunas.map(c => cel(c.nome)).join(';'), ...t.linhas.map(l => t.colunas.map((c, i) => cel(l[i])).join(';'))].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + texto], { type: 'text/csv;charset=utf-8' }));
    a.download = t.nome.replace(/[\\/:*?"<>|]/g, '_') + '.csv';
    document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

// ---------- editar (planilha) ----------

/** Texto copiado do Excel/Planilhas (tab entre colunas, quebra entre linhas) -> matriz. */
export function lerColado(texto) {
    const linhas = String(texto).replace(/\r/g, '').split('\n');
    while (linhas.length && linhas[linhas.length - 1] === '') linhas.pop();
    return linhas.map(l => l.split('\t'));
}

const adivinharTipo = (nome, valores) => {
    const preenchidos = valores.filter(v => v !== '' && v != null);
    if (!preenchidos.length) return 'TEXTO';
    if (preenchidos.every(v => /%\s*$/.test(v))) return 'PERCENTUAL';
    if (preenchidos.every(v => numero(v) != null)) {
        return /R\$|pre[çc]o|valor|mensal|instala|taxa|total/i.test(nome) || preenchidos.some(v => /R\$|,\d{2}$/.test(v)) ? 'MOEDA' : 'NUMERO';
    }
    return 'TEXTO';
};

function editor(el, ctx, original) {
    const t = {
        id: original.id, nome: original.nome, descricao: original.descricao || '',
        colunas: original.colunas.map(c => ({ ...c })),
        linhas: original.linhas.map(l => original.colunas.map((c, i) => l[i] ?? '')),
    };
    if (!t.linhas.length) t.linhas.push(t.colunas.map(() => ''));
    const voltar = () => (t.id ? ctx.ir('portfolio/tabela/' + t.id) : ctx.ir('portfolio/tabelas'));

    montar(el, html`
        <a class="voltar" href="#/portfolio/tabelas">← Tabelas de preço</a>
        <div class="cabecalho">
            <div><h1>${t.id ? 'Editar tabela de preço' : 'Nova tabela de preço'}</h1>
                <p class="suave">Escreva como numa planilha. Dica: copie as células no Excel e cole em qualquer célula daqui (Ctrl+V).</p></div>
            <div class="acoes-ficha">
                <button class="botao secundario" type="button" data-cancelar>Cancelar</button>
                <button class="botao" type="button" data-salvar>Salvar tabela</button>
            </div>
        </div>
        <div class="erro-form" role="alert" data-erro></div>
        <section class="cartao">
            <div class="grade-2 compacta">
                <div class="campo"><label for="tp-nome">Nome da tabela</label><input id="tp-nome" maxlength="120" value="${t.nome}" placeholder="Ex.: Links dedicados – dezembro"></div>
                <div class="campo"><label for="tp-desc">Descrição (opcional)</label><input id="tp-desc" maxlength="1000" value="${t.descricao}" placeholder="Ex.: Válida para novos contratos"></div>
            </div>
            <div class="barra-planilha">
                <button class="botao secundario mini" type="button" data-add-col>+ Coluna</button>
                <button class="botao secundario mini" type="button" data-add-linha>+ Linha</button>
                <button class="botao secundario mini" type="button" data-colar>Colar planilha inteira</button>
                <span class="suave pequeno" data-contagem></span>
            </div>
            <div class="tabela-rolagem alta" data-planilha></div>
        </section>`);

    const caixa = el.querySelector('[data-planilha]');
    const contar = () => { el.querySelector('[data-contagem]').textContent = `${t.colunas.length} coluna(s) · ${t.linhas.length} linha(s)`; };
    const desenhar = (foco) => {
        montar(caixa, html`<table class="planilha">
            <thead><tr><th class="num-linha">#</th>${t.colunas.map((c, j) => html`
                <th><div class="cab-coluna">
                    <input data-col-nome="${j}" value="${c.nome}" maxlength="60" aria-label="Nome da coluna ${j + 1}">
                    <select data-col-tipo="${j}" aria-label="Tipo da coluna ${j + 1}">${Object.entries(TIPOS).map(([k, n]) => html`<option value="${k}" ${k === c.tipo ? 'selected' : ''}>${n}</option>`)}</select>
                    ${t.colunas.length > 1 ? html`<button class="link perigo" type="button" data-rem-col="${j}" aria-label="Remover coluna ${c.nome}" title="Remover coluna">×</button>` : ''}
                </div></th>`)}<th></th></tr></thead>
            <tbody>${t.linhas.map((l, i) => html`<tr>
                <td class="num-linha">${i + 1}</td>
                ${t.colunas.map((c, j) => html`<td><input data-cel="${i},${j}" value="${l[j] ?? ''}" maxlength="300" class="${c.tipo === 'TEXTO' ? '' : 'num'}" aria-label="${c.nome}, linha ${i + 1}"></td>`)}
                <td><button class="link perigo" type="button" data-rem-linha="${i}" aria-label="Remover linha ${i + 1}" title="Remover linha">×</button></td>
            </tr>`)}</tbody></table>`);
        contar();
        if (foco) caixa.querySelector(`[data-cel="${foco}"]`)?.focus();
    };

    caixa.addEventListener('input', e => {
        const x = e.target;
        if (x.dataset.cel) { const [i, j] = x.dataset.cel.split(',').map(Number); t.linhas[i][j] = x.value; }
        else if (x.dataset.colNome) t.colunas[Number(x.dataset.colNome)].nome = x.value;
    });
    caixa.addEventListener('change', e => {
        if (e.target.dataset.colTipo) { t.colunas[Number(e.target.dataset.colTipo)].tipo = e.target.value; desenhar(); }
    });
    caixa.addEventListener('click', e => {
        const rc = e.target.closest('[data-rem-col]'), rl = e.target.closest('[data-rem-linha]');
        if (rc) { const j = Number(rc.dataset.remCol); t.colunas.splice(j, 1); t.linhas.forEach(l => l.splice(j, 1)); desenhar(); }
        if (rl) { t.linhas.splice(Number(rl.dataset.remLinha), 1); if (!t.linhas.length) t.linhas.push(t.colunas.map(() => '')); desenhar(); }
    });
    // Enter desce para a linha de baixo (e cria uma nova no fim), como na planilha.
    caixa.addEventListener('keydown', e => {
        const x = e.target;
        if (e.key !== 'Enter' || !x.dataset.cel) return;
        e.preventDefault();
        const [i, j] = x.dataset.cel.split(',').map(Number);
        if (i + 1 >= t.linhas.length) { t.linhas.push(t.colunas.map(() => '')); desenhar(`${i + 1},${j}`); }
        else caixa.querySelector(`[data-cel="${i + 1},${j}"]`)?.focus();
    });
    // Colar várias células do Excel a partir da célula clicada.
    caixa.addEventListener('paste', e => {
        const x = e.target;
        if (!x.dataset.cel) return;
        const texto = e.clipboardData.getData('text/plain');
        if (!/[\t\n]/.test(texto.replace(/\n$/, ''))) return; // valor simples: colagem normal
        e.preventDefault();
        const m = lerColado(texto);
        const [i0, j0] = x.dataset.cel.split(',').map(Number);
        const larg = Math.max(...m.map(l => l.length));
        while (t.colunas.length < j0 + larg) { t.colunas.push({ nome: 'Coluna ' + (t.colunas.length + 1), tipo: 'TEXTO' }); t.linhas.forEach(l => l.push('')); }
        while (t.linhas.length < i0 + m.length) t.linhas.push(t.colunas.map(() => ''));
        m.forEach((l, di) => l.forEach((v, dj) => { t.linhas[i0 + di][j0 + dj] = v.trim(); }));
        desenhar(x.dataset.cel);
        aviso(`${m.length} linha(s) coladas.`);
    });

    el.querySelector('[data-add-col]').addEventListener('click', () => {
        t.colunas.push({ nome: 'Coluna ' + (t.colunas.length + 1), tipo: 'TEXTO' }); t.linhas.forEach(l => l.push('')); desenhar();
        caixa.querySelector(`[data-col-nome="${t.colunas.length - 1}"]`)?.select();
    });
    el.querySelector('[data-add-linha]').addEventListener('click', () => { t.linhas.push(t.colunas.map(() => '')); desenhar(`${t.linhas.length - 1},0`); });
    el.querySelector('[data-colar]').addEventListener('click', () => colarTudo(t, desenhar));
    el.querySelector('[data-cancelar]').addEventListener('click', voltar);
    el.querySelector('[data-salvar]').addEventListener('click', async e => {
        const erro = el.querySelector('[data-erro]');
        erro.textContent = '';
        const corpo = { nome: el.querySelector('#tp-nome').value, descricao: el.querySelector('#tp-desc').value, colunas: t.colunas, linhas: t.linhas };
        if (!corpo.nome.trim()) { erro.textContent = 'Dê um nome para a tabela.'; el.querySelector('#tp-nome').focus(); return; }
        e.target.disabled = true;
        try {
            const salva = t.id ? await api.put('/api/tabelas-preco/' + t.id, corpo) : await api.post('/api/tabelas-preco', corpo);
            aviso('Tabela salva.');
            ctx.ir('portfolio/tabela/' + salva.id);
        } catch (err) {
            erro.textContent = err.message;
            erro.scrollIntoView({ block: 'center', behavior: 'smooth' });
        } finally { e.target.disabled = false; }
    });
    desenhar();
}

/** "Colar planilha inteira": a 1ª linha vira o nome das colunas e o tipo é adivinhado. */
async function colarTudo(t, desenhar) {
    const { modal, aoEnviar } = await import('../ui.js');
    const { el, fechar } = modal(html`
        <h2>Colar planilha inteira</h2>
        <p class="suave">No Excel ou no Google Planilhas, selecione a tabela <strong>com o cabeçalho</strong>, copie (Ctrl+C) e cole aqui. Isso substitui o que está na tabela.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo"><label for="tp-colar">Planilha</label><textarea id="tp-colar" name="texto" rows="10" class="mono" placeholder="Produto&#9;Mensal 12m&#9;Mensal 24m&#10;Link 500 MB&#9;1.500,00&#9;1.350,00"></textarea></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Usar estes dados</button></div>
        </form>`);
    aoEnviar(el.querySelector('form'), async d => {
        const m = lerColado(d.texto || '');
        if (m.length < 1 || !m[0].some(c => c.trim())) throw new Error('Cole a planilha com a linha de cabeçalho.');
        const larg = Math.max(...m.map(l => l.length));
        const cab = Array.from({ length: larg }, (_, j) => (m[0][j] || '').trim() || 'Coluna ' + (j + 1));
        const usados = new Set();
        const nomes = cab.map(n => { let x = n, k = 2; while (usados.has(x.toLowerCase())) x = `${n} ${k++}`; usados.add(x.toLowerCase()); return x.slice(0, 60); });
        const corpo = m.slice(1).map(l => Array.from({ length: larg }, (_, j) => (l[j] || '').trim())).filter(l => l.some(Boolean));
        t.colunas = nomes.map((n, j) => ({ nome: n, tipo: adivinharTipo(n, corpo.map(l => l[j])) }));
        t.linhas = corpo.length ? corpo : [t.colunas.map(() => '')];
        fechar();
        desenhar();
        aviso(`${corpo.length} linha(s) e ${nomes.length} coluna(s). Confira os tipos das colunas e salve.`);
    });
}

