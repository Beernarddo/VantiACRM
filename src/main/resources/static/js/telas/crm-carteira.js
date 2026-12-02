// CRM > Clientes > Carteira: lista de clientes como o Pós Venda do Nexo (farol, periodicidade,
// último contato, "sem contato +30d", "fora da periodicidade").
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { cnpjFmt, data, seloSituacao, seloFarol, formOrganizacao, paginacao, gerencia, equipe, SITUACAO } from '../comum.js';

const padrao = () => ({ q: '', resp: null, situacao: '', farol: '', sem30: false, fora: false, pagina: 0 });
const f = padrao();

export async function tela(el, ctx) {
    const base = new URLSearchParams();
    if (f.q) base.set('q', f.q);
    if (f.resp) base.set('responsavelId', f.resp);
    if (f.situacao) base.set('situacao', f.situacao);
    const lista = new URLSearchParams(base);
    if (f.farol) lista.set('farol', f.farol);
    if (f.sem30) lista.set('semContato30', 'true');
    if (f.fora) lista.set('foraDaPeriodicidade', 'true');
    lista.set('pagina', f.pagina);
    const [r, resumo, time] = await Promise.all([
        api.get('/api/organizacoes?' + lista),
        api.get('/api/organizacoes/resumo?' + base),
        gerencia(ctx) ? equipe() : equipe().catch(() => []),
    ]);
    const chip = (ativo, attrs, conteudo) => html`<button type="button" class="chip ${ativo ? 'ativo' : ''}" ${attrs} aria-pressed="${ativo}">${conteudo}</button>`;

    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <div><h1>Carteira de clientes</h1>
                <p class="suave">${resumo.porSituacao.CLIENTE} cliente(s) ativo(s) · ${resumo.porSituacao.PROSPECT} prospect(s) · ${resumo.total} no total</p></div>
            <div class="acoes-ficha">
                <input type="search" data-busca placeholder="Buscar cliente, CNPJ, telefone..." value="${f.q}" aria-label="Buscar cliente" style="width:280px">
                <button class="botao" type="button" data-novo>Cadastrar cliente</button>
            </div>
        </div>

        <div class="barra-filtros">
            <label class="filtro-inline"><span class="suave pequeno">Responsável</span>
                <select data-resp><option value="">Todos</option>
                    ${time.map(u => html`<option value="${u.id}" ${String(u.id) === String(f.resp ?? '') ? 'selected' : ''}>${u.nome}</option>`)}</select></label>
            <label class="filtro-inline"><span class="suave pequeno">Situação</span>
                <select data-situacao><option value="">Todas</option>
                    ${Object.entries(SITUACAO).map(([k, n]) => html`<option value="${k}" ${k === f.situacao ? 'selected' : ''}>${n}</option>`)}</select></label>
            ${chip(f.sem30, html`data-sem30`, html`⏰ Sem contato +30d <span class="contagem">${resumo.semContato30}</span>`)}
            ${chip(f.fora, html`data-fora`, html`Fora da periodicidade <span class="contagem">${resumo.foraDaPeriodicidade}</span>`)}
        </div>
        <div class="chips" role="group" aria-label="Farol">
            ${chip(!f.farol, html`data-farol=""`, html`Todos os faróis`)}
            ${['Verde', 'Amarelo', 'Vermelho', 'Roxo'].map(x => chip(f.farol === x, html`data-farol="${x}"`,
                html`<span class="farol farol-${x.toLowerCase()}"><span class="bolinha" aria-hidden="true"></span>${x}</span> <span class="contagem">${resumo.porFarol[x]}</span>`))}
            ${chip(f.farol === 'SEM', html`data-farol="SEM"`, html`Sem farol <span class="contagem">${resumo.porFarol.SEM}</span>`)}
        </div>

        <section class="cartao" style="padding:8px 12px">
            ${r.itens.length ? html`
                <div class="tabela-rolagem alta"><table>
                    <thead><tr><th>Cliente</th><th class="opcional">Responsável</th><th>Situação</th><th>Farol</th>
                        <th class="opcional">Status pós-venda</th><th>Último contato</th><th class="opcional">Periodicidade</th></tr></thead>
                    <tbody>${r.itens.map(c => html`
                        <tr class="clicavel" data-id="${c.id}">
                            <td><a class="forte" href="#/organizacao/${c.id}">${c.nome}</a><div class="suave pequeno">${cnpjFmt(c.documento) || c.nomeFantasia || ''}</div></td>
                            <td class="opcional">${c.responsavel?.nome || html`<span class="suave">—</span>`}</td>
                            <td>${seloSituacao(c.situacao)}</td>
                            <td>${seloFarol(c.farol)}</td>
                            <td class="opcional">${c.statusPosVenda || html`<span class="suave">—</span>`}</td>
                            <td class="${c.foraDaPeriodicidade ? 'atrasada' : ''}">${c.ultimoContato ? data(c.ultimoContato) : html`<span class="${c.foraDaPeriodicidade ? '' : 'suave'}">nunca</span>`}
                                ${c.foraDaPeriodicidade ? html`<div class="pequeno">fora da periodicidade</div>` : ''}</td>
                            <td class="opcional">${c.periodicidade || html`<span class="suave">—</span>`}</td>
                        </tr>`)}</tbody>
                </table></div>
                ${paginacao(r)}` : html`
                <div class="vazio"><strong>Nenhum cliente ${f.q || f.farol || f.sem30 || f.fora || f.situacao || f.resp ? 'com esses filtros' : 'cadastrado'}</strong>
                    Cadastre pelo botão "Cadastrar cliente". Venda ganha também transforma a empresa em cliente ativo.</div>`}
        </section>`);

    const recarregar = () => tela(el, ctx);
    const mudar = alteracao => { Object.assign(f, alteracao, { pagina: 0 }); recarregar(); };
    let t;
    el.querySelector('[data-busca]').addEventListener('input', e => {
        clearTimeout(t);
        t = setTimeout(async () => {
            f.q = e.target.value; f.pagina = 0;
            await recarregar();
            const c = el.querySelector('[data-busca]'); c.focus(); c.setSelectionRange(c.value.length, c.value.length);
        }, 350);
    });
    el.querySelector('[data-resp]').addEventListener('change', e => mudar({ resp: e.target.value || null }));
    el.querySelector('[data-situacao]').addEventListener('change', e => mudar({ situacao: e.target.value }));
    el.querySelector('[data-sem30]').addEventListener('click', () => mudar({ sem30: !f.sem30 }));
    el.querySelector('[data-fora]').addEventListener('click', () => mudar({ fora: !f.fora }));
    el.querySelectorAll('[data-farol]').forEach(b => b.addEventListener('click', () => mudar({ farol: b.dataset.farol })));
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { f.pagina = Number(b.dataset.pagina); recarregar(); }));
    el.querySelectorAll('tr[data-id]').forEach(tr => tr.addEventListener('click', e => {
        if (!e.target.closest('a, button')) ctx.ir('organizacao/' + tr.dataset.id);
    }));
    el.querySelector('[data-novo]').addEventListener('click', async () => {
        const o = await formOrganizacao(ctx);
        if (o) ctx.ir('organizacao/' + o.id);
    });
}
