// CRM > Leads: tabela padrão de leads (mesmas colunas da tabela de leads que o Nexo puxa).
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { temModulo } from '../perfil.js';
import { notaLead, data, seloLead, cnpjFmt, formLead, formImportar, mostrarLayout, paginacao, STATUS_LEAD } from '../comum.js';
import { cartaoFiltros, ligarFiltros, query } from './crm-filtros.js';

const padrao = () => ({ status: 'TODOS', resp: null, produto: null, periodo: 'tudo', de: null, ate: null, q: null, pagina: 0 });
const f = padrao();
let porNota = false;

export async function tela(el, ctx) {
    const qs = query(f, 'interesse');
    const [r, resumo, opcoes] = await Promise.all([
        api.get(`/api/leads?${qs}&status=${f.status}&pagina=${f.pagina}${porNota ? '&ordem=nota' : ''}`),
        api.get('/api/leads/resumo?' + qs),
        api.get('/api/leads/opcoes'),
    ]);
    const filtros = await cartaoFiltros(ctx, f, {
        status: [['TODOS', 'Todos'], ...Object.entries(STATUS_LEAD)],
        rotuloProduto: 'Interesse', produtos: opcoes.interesses,
        placeholder: 'Razão social, CNPJ, contato, código...',
    });
    const inicio = f.pagina * 50;
    const temNota = porNota || r.itens.some(l => l.pontuacao != null);

    montar(el, html`
        ${filtros}
        <div class="indicadores cinco">
            <div class="cartao indicador"><div class="rotulo-ind">Total de leads</div><div class="valor">${resumo.total}</div><div class="detalhe">no período</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Novos</div><div class="valor">${resumo.novos}</div><div class="detalhe">ainda sem contato</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Em contato</div><div class="valor">${resumo.emContato}</div><div class="detalhe">${resumo.qualificados} qualificado(s)</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Convertidos</div><div class="valor">${resumo.convertidos}</div>
                <div class="detalhe">${resumo.conversao == null ? 'viraram oportunidade' : resumo.conversao + '% de conversão'}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Descartados</div><div class="valor">${resumo.descartados}</div><div class="detalhe">sem interesse</div></div>
        </div>
        <section class="cartao tabela-crm">
            <div class="tabela-topo">
                <h2>Leads <span class="suave pequeno">${r.total} registro(s)</span></h2>
                <div class="acoes-ficha">
                    ${temNota ? html`<button class="botao secundario" type="button" data-nota aria-pressed="${porNota}">${porNota ? 'Ordenado por nota ✓' : 'Ordenar por nota'}</button>` : ''}
                    ${temModulo('integracoes') ? html`<button class="botao secundario" type="button" data-importar>Importar planilha</button>` : ''}
                    <button class="botao" type="button" data-novo>Novo lead</button>
                </div>
            </div>
            ${r.itens.length ? html`
                <div class="tabela-rolagem alta"><table class="tabela-dados">
                    <thead><tr>
                        <th>#</th>${temNota ? html`<th class="num" title="Nota do lead (0 a 100), pelas regras de Configurações › Pontuação de leads">Nota</th>` : ''}<th>Código</th><th>Razão social</th><th>CNPJ</th><th>Contato</th><th>Telefone</th><th>Interesse</th>
                        <th>Status</th><th>Campanha</th><th>Origem</th><th>Responsável</th><th>Inclusão</th><th></th>
                    </tr></thead>
                    <tbody>${r.itens.map((l, i) => html`
                        <tr class="clicavel" data-lead="${l.id}">
                            <td class="suave">${inicio + i + 1}</td>
                            ${temNota ? html`<td class="num">${notaLead(l.pontuacao)}</td>` : ''}
                            <td class="suave">${l.codigoExterno || '—'}</td>
                            <td><strong>${l.razaoSocial}</strong></td>
                            <td>${cnpjFmt(l.cnpj) || html`<span class="suave">—</span>`}</td>
                            <td>${l.contatoNome || html`<span class="suave">—</span>`}</td>
                            <td>${l.telefone || html`<span class="suave">—</span>`}</td>
                            <td>${l.interesse || html`<span class="suave">—</span>`}</td>
                            <td>${seloLead(l.status)}</td>
                            <td>${l.campanha || html`<span class="suave">—</span>`}</td>
                            <td>${l.origem || html`<span class="suave">—</span>`}</td>
                            <td>${l.responsavel.nome}</td>
                            <td>${data(l.criadoEm)}</td>
                            <td>${l.status === 'CONVERTIDO'
                                ? html`<a class="botao secundario mini" href="#/oportunidade/${l.oportunidadeId}">Ver oportunidade</a>`
                                : html`<button class="botao mini" type="button" data-converter="${l.id}">Gerar oportunidade</button>`}</td>
                        </tr>`)}
                    </tbody>
                </table></div>
                ${paginacao(r)}` : html`
                <div class="vazio"><strong>Nenhum lead ${f.q || f.status !== 'TODOS' || f.periodo !== 'tudo' ? 'com esses filtros' : 'cadastrado'}</strong>
                    Cadastre pelo botão "Novo lead". A integração com outro CRM vai preencher esta mesma tabela.</div>`}
        </section>`);

    const recarregar = () => tela(el, ctx);
    el.querySelector('[data-nota]')?.addEventListener('click', () => { porNota = !porNota; f.pagina = 0; recarregar(); });
    ligarFiltros(el, f, padrao, recarregar);
    el.querySelector('[data-importar]')?.addEventListener('click', async () => { if (await formImportar('leads')) recarregar(); });
    el.querySelector('[data-novo]').addEventListener('click', async () => { if (await formLead(ctx)) recarregar(); });
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { f.pagina = Number(b.dataset.pagina); recarregar(); }));
    el.querySelectorAll('tr[data-lead]').forEach(tr => tr.addEventListener('click', async e => {
        if (e.target.closest('a, button')) return;
        const lead = r.itens.find(l => String(l.id) === tr.dataset.lead);
        const res = await formLead(ctx, lead);
        if (res?.convertido) ctx.ir('oportunidade/' + res.convertido.id); else if (res) recarregar();
    }));
    el.querySelectorAll('[data-converter]').forEach(b => b.addEventListener('click', async () => {
        const { formConverter } = await import('../comum.js');
        const op = await formConverter(r.itens.find(l => String(l.id) === b.dataset.converter));
        if (op) ctx.ir('oportunidade/' + op.id);
    }));
}
