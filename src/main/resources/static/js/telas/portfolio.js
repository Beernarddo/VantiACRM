// Portfólio (como no Nexo): catálogo de produtos com preço de tabela. Todos veem; gestão cadastra.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso } from '../ui.js';
import { reais, gerencia, lerValor, valorParaInput } from '../comum.js';

const estado = { inativos: false, q: '' };

export async function tela(el, ctx) {
    // portfolio/tabelas = lista de tabelas de preço; portfolio/tabela/{id|nova} = ver/editar.
    if (ctx.params[0] === 'tabelas' || ctx.params[0] === 'tabela') {
        const m = await import('./tabelas-preco.js?v=1');
        return ctx.params[0] === 'tabelas' ? m.lista(el, ctx) : m.detalhe(el, ctx, ctx.params[1]);
    }
    const lista = await api.get('/api/produtos?inativos=' + estado.inativos);
    const q = estado.q.trim().toLowerCase();
    const filtrada = q ? lista.filter(p => [p.nome, p.codigo, p.descricao].some(x => (x || '').toLowerCase().includes(q))) : lista;

    montar(el, html`
        <div class="cabecalho">
            <div><h1>Portfólio</h1><p class="suave">${lista.filter(p => p.ativo).length} produto(s) à venda. Use nas propostas das oportunidades.</p></div>
            <div class="acoes-ficha">
                <input type="search" data-busca placeholder="Buscar produto" value="${estado.q}" aria-label="Buscar produto" style="width:220px">
                ${gerencia(ctx) ? html`<button class="botao" type="button" data-novo>Novo produto</button>` : ''}
            </div>
        </div>
        <div class="abas" role="tablist">
            <button role="tab" type="button" aria-selected="true">Produtos</button>
            <button role="tab" type="button" aria-selected="false" data-ir="portfolio/tabelas">Tabelas de preço</button>
        </div>
        ${gerencia(ctx) ? html`<label class="tipo" style="margin-bottom:12px"><input type="checkbox" data-inativos ${estado.inativos ? 'checked' : ''}><span>Mostrar inativos</span></label>` : ''}
        <section class="cartao" style="padding:8px 12px">
            ${filtrada.length ? html`<div class="tabela-rolagem"><table>
                <thead><tr><th>Produto</th><th class="opcional">Código</th><th class="num">Mensal</th><th class="num">Instalação</th><th class="opcional">Unidade</th>${gerencia(ctx) ? html`<th></th>` : ''}</tr></thead>
                <tbody>${filtrada.map(p => html`
                    <tr class="${p.ativo ? '' : 'inativo'}">
                        <td><strong>${p.nome}</strong>${p.ativo ? '' : html` <span class="selo cinza">inativo</span>`}
                            ${p.descricao ? html`<div class="suave pequeno">${p.descricao}</div>` : ''}</td>
                        <td class="opcional">${p.codigo || html`<span class="suave">—</span>`}</td>
                        <td class="num">${p.precoMensal != null ? reais(p.precoMensal) : html`<span class="suave">—</span>`}</td>
                        <td class="num">${p.precoInstalacao != null ? reais(p.precoInstalacao) : html`<span class="suave">—</span>`}</td>
                        <td class="opcional">${p.unidade || ''}</td>
                        ${gerencia(ctx) ? html`<td><button class="botao secundario mini" type="button" data-editar="${p.id}">Editar</button></td>` : ''}
                    </tr>`)}</tbody>
            </table></div>` : html`<div class="vazio"><strong>${q ? 'Nenhum produto encontrado' : 'Catálogo vazio'}</strong>
                ${gerencia(ctx) ? 'Cadastre o que a empresa vende, com o preço de tabela.' : 'Peça ao gestor para cadastrar os produtos.'}</div>`}
        </section>`);

    const recarregar = () => tela(el, ctx);
    el.querySelector('[data-ir]').addEventListener('click', () => ctx.ir('portfolio/tabelas'));
    let t;
    el.querySelector('[data-busca]').addEventListener('input', e => {
        clearTimeout(t);
        t = setTimeout(async () => { estado.q = e.target.value; await recarregar(); const c = el.querySelector('[data-busca]'); c.focus(); c.setSelectionRange(c.value.length, c.value.length); }, 250);
    });
    el.querySelector('[data-inativos]')?.addEventListener('change', e => { estado.inativos = e.target.checked; recarregar(); });
    el.querySelector('[data-novo]')?.addEventListener('click', async () => { if (await formProduto()) recarregar(); });
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', async () => {
        if (await formProduto(lista.find(p => String(p.id) === b.dataset.editar))) recarregar();
    }));
}

function formProduto(p) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${p ? 'Editar produto' : 'Novo produto'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="pr-nome">Nome</label><input id="pr-nome" name="nome" maxlength="120" required value="${p?.nome || ''}"></div>
                    <div class="campo"><label for="pr-cod">Código</label><input id="pr-cod" name="codigo" maxlength="40" value="${p?.codigo || ''}"></div>
                </div>
                <div class="grade-3 compacta">
                    <div class="campo"><label for="pr-mens">Preço mensal (R$)</label><input id="pr-mens" name="precoMensal" inputmode="decimal" value="${valorParaInput(p?.precoMensal)}"></div>
                    <div class="campo"><label for="pr-inst">Instalação (R$)</label><input id="pr-inst" name="precoInstalacao" inputmode="decimal" value="${valorParaInput(p?.precoInstalacao)}"></div>
                    <div class="campo"><label for="pr-un">Unidade</label><input id="pr-un" name="unidade" maxlength="20" list="pr-uns" value="${p?.unidade || ''}">
                        <datalist id="pr-uns"><option>unidade</option><option>licença</option><option>linha</option><option>ramal</option><option>hora</option></datalist></div>
                </div>
                <div class="campo"><label for="pr-desc">Descrição</label><textarea id="pr-desc" name="descricao" maxlength="1000" rows="3">${p?.descricao || ''}</textarea></div>
                ${p ? html`<label class="tipo" style="margin-bottom:12px"><input type="checkbox" name="ativo" value="true" ${p.ativo ? 'checked' : ''}><span>À venda (ativo)</span></label>` : ''}
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = { nome: d.nome, codigo: d.codigo, descricao: d.descricao, unidade: d.unidade,
                precoMensal: lerValor(d.precoMensal), precoInstalacao: lerValor(d.precoInstalacao), ativo: p ? d.ativo === 'true' : true };
            if (p) await api.put('/api/produtos/' + p.id, corpo); else await api.post('/api/produtos', corpo);
            fechar();
            aviso('Produto salvo.');
            resolve(true);
        });
    });
}
