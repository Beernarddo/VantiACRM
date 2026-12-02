// CRM > Clientes > Contatos: as pessoas dos clientes. Busca por nome, empresa, cargo, e-mail ou telefone.
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { formContato, paginacao, botoesContato } from '../comum.js';

const estado = { q: '', pagina: 0 };

export async function tela(el, ctx) {
    const r = await api.get(`/api/contatos?q=${encodeURIComponent(estado.q)}&pagina=${estado.pagina}`);
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <div><h1>Contatos</h1><p class="suave">${r.total} pessoa(s) dos clientes</p></div>
            <div class="acoes-ficha">
                <input type="search" data-busca-lista placeholder="Nome, empresa, cargo, e-mail ou telefone" value="${estado.q}" aria-label="Buscar contato" style="width:300px">
                <button class="botao" type="button" data-novo>Cadastrar contato</button>
            </div>
        </div>
        <div class="cartao" style="padding:8px 12px">
            ${r.itens.length ? html`
                <div class="tabela-rolagem alta"><table>
                    <thead><tr><th>Nome</th><th>Cliente</th><th class="opcional">Cargo · Depto.</th><th class="opcional">Papéis</th><th>Falar</th></tr></thead>
                    <tbody>${r.itens.map(c => html`
                        <tr>
                            <td><a class="forte" href="#/contato/${c.id}">${c.nome}</a></td>
                            <td>${c.organizacao ? html`<a href="#/organizacao/${c.organizacao.id}">${c.organizacao.nome}</a>` : html`<span class="suave">—</span>`}</td>
                            <td class="opcional">${[c.cargo, c.departamento].filter(Boolean).join(' · ') || html`<span class="suave">—</span>`}</td>
                            <td class="opcional">${c.papeis.length ? c.papeis.map(p => html`<span class="selo">${p}</span> `) : html`<span class="suave">—</span>`}</td>
                            <td><div class="acoes-contato">${botoesContato(c)}</div></td>
                        </tr>`)}
                    </tbody>
                </table></div>
                ${paginacao(r)}` : html`
                <div class="vazio"><strong>${estado.q ? 'Nenhum contato encontrado' : 'Nenhum contato cadastrado'}</strong>${estado.q ? 'Tente outra busca.' : 'Cadastre as pessoas de cada cliente.'}</div>`}
        </div>`);

    let t;
    el.querySelector('[data-busca-lista]').addEventListener('input', e => {
        clearTimeout(t);
        t = setTimeout(async () => {
            estado.q = e.target.value; estado.pagina = 0;
            await tela(el, ctx);
            const campo = el.querySelector('[data-busca-lista]');
            campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length);
        }, 300);
    });
    el.querySelectorAll('[data-pagina]').forEach(b => b.addEventListener('click', () => { estado.pagina = Number(b.dataset.pagina); tela(el, ctx); }));
    el.querySelector('[data-novo]').addEventListener('click', async () => {
        const c = await formContato(ctx);
        if (c) ctx.ir('contato/' + c.id);
    });
}
