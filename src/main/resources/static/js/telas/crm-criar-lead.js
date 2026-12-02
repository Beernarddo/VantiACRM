// CRM > Prospecção > Criar lead: cadastro do lead em página (como no CRM da empresa), com aviso
// de duplicidade pelo CNPJ / telefone antes de salvar.
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';
import { campoResponsavel, cnpjFmt, seloLead, STATUS_LEAD, formConverter, camposDe, htmlCampos, lerCampos } from '../comum.js';
import { crmEstado } from './crm-estado.js';

export async function tela(el, ctx) {
    const pre = crmEstado.prefillLead || {};
    crmEstado.prefillLead = null;
    const [resp, opcoes, defs] = await Promise.all([
        campoResponsavel(ctx, null, 'Responsável pelo lead'),
        api.get('/api/leads/opcoes').catch(() => ({ interesses: [], campanhas: [] })),
        camposDe('LEAD'),
    ]);

    montar(el, html`
        <form class="cartao form-pagina" novalidate>
            <h1>Criar lead</h1>
            <p class="suave">Empresa interessada que ainda não é cliente. Quando qualificar, gere a oportunidade a partir dela.</p>
            <div class="erro-form" role="alert"></div>

            <h3 class="secao-form">Empresa</h3>
            <div class="grade-2 compacta">
                <div class="campo"><label for="cl-razao">Razão social *</label><input id="cl-razao" name="razaoSocial" maxlength="160" required value="${pre.razaoSocial || ''}"></div>
                <div class="campo"><label for="cl-cnpj">CNPJ</label><input id="cl-cnpj" name="cnpj" maxlength="20" inputmode="numeric" value="${cnpjFmt(pre.cnpj)}"></div>
            </div>
            <div data-duplicado></div>

            <h3 class="secao-form">Contato</h3>
            <div class="grade-3 compacta">
                <div class="campo"><label for="cl-contato">Nome do contato</label><input id="cl-contato" name="contatoNome" maxlength="120"></div>
                <div class="campo"><label for="cl-tel">Telefone</label><input id="cl-tel" name="telefone" type="tel" maxlength="30" value="${pre.telefone || ''}"></div>
                <div class="campo"><label for="cl-email">E-mail</label><input id="cl-email" name="email" type="email" maxlength="160"></div>
            </div>

            <h3 class="secao-form">Prospecção</h3>
            <div class="grade-3 compacta">
                <div class="campo"><label for="cl-int">Interesse</label><input id="cl-int" name="interesse" maxlength="120" list="cl-ints" placeholder="Produto de interesse">
                    <datalist id="cl-ints">${opcoes.interesses.map(i => html`<option>${i}</option>`)}</datalist></div>
                <div class="campo"><label for="cl-status">Status</label>
                    <select id="cl-status" name="status">${Object.entries(STATUS_LEAD).filter(([k]) => k !== 'CONVERTIDO')
                        .map(([k, n]) => html`<option value="${k}">${n}</option>`)}</select></div>
                <div class="campo"><label for="cl-origem">Origem</label><input id="cl-origem" name="origem" maxlength="60" list="cl-origens">
                    <datalist id="cl-origens"><option>Prospecção ativa</option><option>Indicação</option><option>Site</option><option>Redes sociais</option><option>Evento</option></datalist></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="cl-camp">Campanha</label><input id="cl-camp" name="campanha" maxlength="80" list="cl-camps">
                    <datalist id="cl-camps">${opcoes.campanhas.map(c => html`<option>${c}</option>`)}</datalist></div>
                <div>${resp}</div>
            </div>
            ${defs.length ? html`<h3 class="secao-form">Informações adicionais</h3>${htmlCampos(defs)}` : ''}
            <div class="campo"><label for="cl-obs">Observações</label><textarea id="cl-obs" name="observacoes" maxlength="2000" rows="3"></textarea></div>

            <div class="botoes" style="justify-content:flex-start">
                <button class="botao" type="submit" data-depois="lista">Salvar lead</button>
                <button class="botao secundario" type="submit" data-depois="outro">Salvar e criar outro</button>
                <button class="botao secundario" type="submit" data-depois="oportunidade">Salvar e gerar oportunidade</button>
            </div>
        </form>`);

    const form = el.querySelector('form');
    let depois = 'lista';
    form.querySelectorAll('[data-depois]').forEach(b => b.addEventListener('click', () => { depois = b.dataset.depois; }));
    el.querySelector('#cl-razao').focus();

    // Aviso de duplicidade: confere CNPJ e telefone na base inteira assim que a pessoa sai do campo.
    const caixaDup = el.querySelector('[data-duplicado]');
    const conferir = async () => {
        const cnpj = el.querySelector('#cl-cnpj').value.replace(/\D/g, '');
        const tel = el.querySelector('#cl-tel').value.replace(/\D/g, '');
        const termo = cnpj.length >= 8 ? cnpj : tel.length >= 8 ? tel : '';
        if (!termo) { montar(caixaDup, html``); return; }
        const r = await api.get('/api/crm/busca?q=' + termo).catch(() => null);
        if (!r || (!r.clientes.length && !r.leads.length)) { montar(caixaDup, html``); return; }
        montar(caixaDup, html`
            <div class="alerta-duplicado">
                <strong>Atenção: já existe na base</strong>
                <ul>
                    ${r.clientes.map(c => html`<li>Cliente <a href="#/organizacao/${c.id}">${c.nome}</a> · ${c.responsavel?.nome || 'sem responsável'}</li>`)}
                    ${r.leads.map(l => html`<li>Lead <strong>${l.razaoSocial}</strong> ${seloLead(l.status)} · ${l.responsavel.nome}</li>`)}
                </ul>
                <span class="pequeno">Confira antes de criar outro para não prospectar duas vezes a mesma empresa.</span>
            </div>`);
    };
    el.querySelector('#cl-cnpj').addEventListener('blur', conferir);
    el.querySelector('#cl-tel').addEventListener('blur', conferir);
    if (pre.cnpj || pre.telefone) conferir();

    aoEnviar(form, async d => {
        const lead = await api.post('/api/leads', { ...d, responsavelId: d.responsavelId ? Number(d.responsavelId) : null, extras: lerCampos(form, defs) });
        aviso('Lead criado.');
        if (depois === 'outro') { ctx.ir('crm/criar-lead'); return; }
        if (depois === 'oportunidade') {
            const op = await formConverter(lead);
            if (op) { ctx.ir('oportunidade/' + op.id); return; }
        }
        ctx.ir('visao-geral/leads');
    });
}
