// CRM > Oportunidades: tabela padrão de oportunidades (mesmas colunas que o Nexo puxa).
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { temModulo } from '../perfil.js';
import { reais, reaisCurto, data, seloStatus, cnpjFmt, formOportunidade, formImportar, mostrarLayout, paginacao, campoOp } from '../comum.js';
const vis = k => campoOp(k).visivel;
const rot = k => campoOp(k).rotulo;
import { cartaoFiltros, ligarFiltros, query } from './crm-filtros.js';

const padrao = () => ({ status: 'TODAS', etapa: null, resp: null, produto: null, periodo: 'tudo', de: null, ate: null, q: null, pagina: 0 });
const f = padrao();
const valorOuTraco = v => (v == null ? html`<span class="suave">—</span>` : reais(v));

export async function tela(el, ctx) {
    const qs = query(f, 'produto');
    const [r, resumo, produtos, etapas] = await Promise.all([
        api.get(`/api/oportunidades?${qs}&status=${f.status}&pagina=${f.pagina}`),
        api.get('/api/oportunidades/resumo?' + qs),
        api.get('/api/oportunidades/produtos'),
        api.get('/api/funil/etapas'),
    ]);
    const filtros = await cartaoFiltros(ctx, f, {
        status: [['TODAS', 'Todos'], ['ABERTA', 'Em aberto'], ['GANHA', 'Ganhas'], ['PERDIDA', 'Perdidas']],
        etapas, rotuloProduto: 'Produto', produtos,
        placeholder: 'Empresa, CNPJ, título, código...',
    });
    const inicio = f.pagina * 50;

    montar(el, html`
        ${filtros}
        <div class="indicadores cinco">
            <div class="cartao indicador"><div class="rotulo-ind">Total de oportunidades</div><div class="valor">${resumo.total}</div><div class="detalhe">${reaisCurto(resumo.valorTotal)} no período</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Em aberto</div><div class="valor">${resumo.abertas}</div><div class="detalhe">${reaisCurto(resumo.valorAberto)} no funil</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Ganhas</div><div class="valor">${resumo.ganhas}</div><div class="detalhe">${reaisCurto(resumo.valorGanho)}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Perdidas</div><div class="valor">${resumo.perdidas}</div><div class="detalhe">fechadas sem venda</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Conversão</div><div class="valor">${resumo.conversao == null ? '—' : resumo.conversao + '%'}</div>
                <div class="detalhe">${resumo.ganhas} de ${resumo.ganhas + resumo.perdidas} fechada(s)</div></div>
        </div>
        <section class="cartao tabela-crm">
            <div class="tabela-topo">
                <h2>Oportunidades <span class="suave pequeno">${r.total} registro(s)</span></h2>
                <div class="acoes-ficha">
                    ${temModulo('integracoes') ? html`<button class="botao secundario" type="button" data-importar>Importar planilha</button>` : ''}
                    <button class="botao" type="button" data-nova>Nova oportunidade</button>
                </div>
            </div>
            ${r.itens.length ? html`
                <div class="tabela-rolagem alta"><table class="tabela-dados">
                    <thead><tr>
                        <th>#</th><th>Código</th><th>Empresa</th><th>CNPJ</th>${vis('produto') ? html`<th>${rot('produto')}</th>` : ''}${vis('tipo') ? html`<th>${rot('tipo')}</th>` : ''}<th>Status</th>
                        <th>Responsável</th><th>Inclusão</th><th>Previsão</th>${vis('mensalidade') ? html`<th class="num">${rot('mensalidade')}</th>` : ''}${vis('instalacao') ? html`<th class="num">${rot('instalacao')}</th>` : ''}<th class="num">${rot('valor')}</th>
                    </tr></thead>
                    <tbody>${r.itens.map((o, i) => html`
                        <tr class="clicavel" data-op="${o.id}">
                            <td class="suave">${inicio + i + 1}</td>
                            <td class="suave">${o.codigoExterno || '—'}</td>
                            <td><a class="forte" href="#/oportunidade/${o.id}">${o.organizacao?.nome || o.titulo}</a>
                                ${o.organizacao ? html`<div class="suave pequeno">${o.titulo}</div>` : ''}</td>
                            <td>${cnpjFmt(o.cnpj) || html`<span class="suave">—</span>`}</td>
                            ${vis('produto') ? html`<td>${o.produto || html`<span class="suave">—</span>`}</td>` : ''}
                            ${vis('tipo') ? html`<td>${o.tipo || html`<span class="suave">—</span>`}</td>` : ''}
                            <td>${o.status === 'ABERTA' ? html`<span class="selo">${o.etapa.nome}</span>` : seloStatus(o.status)}</td>
                            <td>${o.responsavel.nome}</td>
                            <td>${data(o.criadoEm)}</td>
                            <td><span class="${o.previsaoVencida ? 'selo vermelho' : ''}">${data(o.previsaoFechamento)}</span></td>
                            ${vis('mensalidade') ? html`<td class="num">${valorOuTraco(o.mensalidade)}</td>` : ''}
                            ${vis('instalacao') ? html`<td class="num">${valorOuTraco(o.instalacao)}</td>` : ''}
                            <td class="num"><strong>${reais(o.valor)}</strong></td>
                        </tr>`)}
                    </tbody>
                </table></div>
                ${paginacao(r)}` : html`
                <div class="vazio"><strong>Nenhuma oportunidade ${f.q || f.status !== 'TODAS' || f.periodo !== 'tudo' ? 'com esses filtros' : 'cadastrada'}</strong>
                    Gere a partir de um lead, crie pelo botão "Nova oportunidade" ou deixe a integração preencher.</div>`}
        </section>`);

    const recarregar = () => tela(el, ctx);
    ligarFiltros(el, f, padrao, recarregar);
    el.querySelector('[data-importar]')?.addEventListener('click', async () => { if (await formImportar('oportunidades')) recarregar(); });
    el.querySelector('[data-nova]').addEventListener('click', async () => {
        const op = await formOportunidade(ctx, { etapas });
        if (op) ctx.ir('oportunidade/' + op.id);
    });
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { f.pagina = Number(b.dataset.pagina); recarregar(); }));
    el.querySelectorAll('tr[data-op]').forEach(tr => tr.addEventListener('click', e => {
        if (!e.target.closest('a, button')) ctx.ir('oportunidade/' + tr.dataset.op);
    }));
}
