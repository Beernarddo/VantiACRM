// CRM > Prospecção > Buscar: uma busca só em clientes, leads e contatos (nome, CNPJ, e-mail,
// telefone). Antes de prospectar, confere se já existe e de quem é.
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { moduloLigado } from '../perfil.js';
import { cnpjFmt, seloSituacao, seloFarol, seloLead, botoesContato, formLead, data } from '../comum.js';
import { crmEstado } from './crm-estado.js';

export async function tela(el, ctx) {
    montar(el, html`
        <div class="cartao busca-crm">
            <h1>Buscar</h1>
            <p class="suave">Antes de prospectar, veja se a empresa ou a pessoa já está na base e com quem.</p>
            <input type="search" data-q class="campo-busca-grande" value="${crmEstado.ultimaBusca}"
                   placeholder="Nome da empresa, CNPJ, pessoa, e-mail ou telefone" aria-label="Buscar no CRM" autocomplete="off">
            <p class="dica">Telefone e CNPJ podem ser digitados com ou sem pontuação.</p>
        </div>
        <div data-resultado></div>`);

    const campo = el.querySelector('[data-q]');
    const caixa = el.querySelector('[data-resultado]');
    let t, ultimo = 0;
    const buscar = async () => {
        const q = campo.value.trim();
        crmEstado.ultimaBusca = q;
        const minha = ++ultimo;
        if (q.length < 2) { montar(caixa, html``); return; }
        const r = await api.get('/api/crm/busca?q=' + encodeURIComponent(q));
        if (minha !== ultimo) return;
        desenhar(caixa, r, ctx);
    };
    campo.addEventListener('input', () => { clearTimeout(t); t = setTimeout(buscar, 300); });
    campo.focus();
    if (campo.value) buscar();
}

function desenhar(caixa, r, ctx) {
    const nada = !r.clientes.length && !r.leads.length && !r.contatos.length;
    const pareceCnpj = r.q.replace(/\D/g, '').length === 14;
    montar(caixa, html`
        ${nada ? html`
            <div class="cartao vazio">
                <strong>Nada encontrado para "${r.q}"</strong>
                Ninguém da equipe tem esta empresa ou pessoa. Pode prospectar.
                <div style="margin-top:16px"><button class="botao" type="button" data-criar>Criar lead${pareceCnpj ? ' com este CNPJ' : ` "${r.q}"`}</button></div>
            </div>` : ''}

        ${r.clientes.length ? html`
            <section class="cartao">
                <h2>Clientes <span class="suave pequeno">${r.clientes.length}</span></h2>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Cliente</th><th>Situação</th><th class="opcional">Farol</th><th class="opcional">Responsável</th><th class="opcional">Último contato</th></tr></thead>
                    <tbody>${r.clientes.map(c => html`
                        <tr class="clicavel" data-ir="organizacao/${c.id}">
                            <td><a class="forte" href="#/organizacao/${c.id}">${c.nome}</a>
                                <div class="suave pequeno">${[c.nomeFantasia, cnpjFmt(c.documento), c.telefone].filter(Boolean).join(' · ')}</div></td>
                            <td>${seloSituacao(c.situacao)}</td>
                            <td class="opcional">${seloFarol(c.farol)}</td>
                            <td class="opcional">${c.responsavel?.nome || html`<span class="suave">sem responsável</span>`}</td>
                            <td class="opcional">${c.ultimoContato ? data(c.ultimoContato) : html`<span class="suave">nunca</span>`}</td>
                        </tr>`)}</tbody>
                </table></div>
            </section>` : ''}

        ${r.leads.length && moduloLigado('leads') ? html`
            <section class="cartao">
                <h2>Leads <span class="suave pequeno">${r.leads.length}</span></h2>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Razão social</th><th>Status</th><th>Responsável</th><th></th></tr></thead>
                    <tbody>${r.leads.map(l => html`
                        <tr>
                            <td><strong>${l.razaoSocial}</strong>
                                <div class="suave pequeno">${[cnpjFmt(l.cnpj), l.contatoNome, l.telefone].filter(Boolean).join(' · ')}</div></td>
                            <td>${seloLead(l.status)}</td>
                            <td>${l.responsavel.nome}</td>
                            <td>${l.podeAbrir ? html`<button class="botao secundario mini" type="button" data-lead="${l.id}">Abrir</button>`
                                : html`<span class="suave pequeno">Lead de ${l.responsavel.nome}</span>`}</td>
                        </tr>`)}</tbody>
                </table></div>
            </section>` : ''}

        ${r.contatos.length ? html`
            <section class="cartao">
                <h2>Contatos <span class="suave pequeno">${r.contatos.length}</span></h2>
                <ul class="atividades">${r.contatos.map(c => html`
                    <li class="atividade"><div class="corpo">
                        <a class="forte" href="#/contato/${c.id}" style="font-weight:600">${c.nome}</a>
                        ${c.organizacao ? html` <span class="suave">· <a href="#/organizacao/${c.organizacao.id}">${c.organizacao.nome}</a></span>` : ''}
                        ${c.cargo || c.departamento ? html`<div class="suave pequeno">${[c.cargo, c.departamento].filter(Boolean).join(' · ')}</div>` : ''}
                        <div class="acoes-contato">${botoesContato(c)}</div>
                    </div></li>`)}</ul>
            </section>` : ''}`);

    caixa.querySelector('[data-criar]')?.addEventListener('click', () => {
        const so = r.q.replace(/\D/g, '');
        crmEstado.prefillLead = so.length === 14 ? { cnpj: so } : so.length >= 8 && so.length === r.q.replace(/[\s()+-]/g, '').length ? { telefone: r.q } : { razaoSocial: r.q };
        ctx.ir('crm/criar-lead');
    });
    caixa.querySelectorAll('tr[data-ir]').forEach(tr => tr.addEventListener('click', e => {
        if (!e.target.closest('a, button')) ctx.ir(tr.dataset.ir);
    }));
    caixa.querySelectorAll('[data-lead]').forEach(b => b.addEventListener('click', async () => {
        const lead = await api.get('/api/leads/' + b.dataset.lead);
        const res = await formLead(ctx, lead);
        if (res?.convertido) ctx.ir('oportunidade/' + res.convertido.id);
    }));
}
