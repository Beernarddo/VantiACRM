// CRM: cadastro e prospecção (como o menu "Crm > Prospecção > Buscar / Criar lead" do CRM da empresa).
// Tabelas de Leads/Oportunidades com totais ficam na Visão Geral; Carteira e Contatos, no Relacionamento.
import { html, montar } from '../ui.js';
import { moduloLigado } from '../perfil.js';

const GRUPOS = [
    ['Prospecção', {
        buscar: ['Buscar', './crm-buscar.js'],
        'criar-lead': ['Criar lead', './crm-criar-lead.js'],
        'criar-oportunidade': ['Criar oportunidade', './crm-criar-oportunidade.js'],
    }],
];
const TODAS = Object.assign({}, ...GRUPOS.map(([, abas]) => abas));
// Endereços que mudaram de lugar.
const MUDOU = {
    leads: 'visao-geral/leads', oportunidades: 'visao-geral/oportunidades',
    carteira: 'relacionamento/carteira', empresas: 'relacionamento/carteira', contatos: 'relacionamento/contatos',
};

export async function tela(el, ctx) {
    if (MUDOU[ctx.params[0]]) { location.replace('#/' + MUDOU[ctx.params[0]]); return; }
    // Sem prospecção (Personalização): some o Criar lead.
    const grupos = GRUPOS.map(([g, abas]) => [g, Object.fromEntries(Object.entries(abas).filter(([k]) => k !== 'criar-lead' || moduloLigado('leads')))]);
    const aba = TODAS[ctx.params[0]] && (ctx.params[0] !== 'criar-lead' || moduloLigado('leads')) ? ctx.params[0] : 'buscar';
    montar(el, html`
        <nav class="submenu-crm" aria-label="CRM">
            ${grupos.map(([grupo, abas]) => html`
                <div class="submenu-grupo">
                    <span class="submenu-titulo">${grupo}</span>
                    <div class="submenu-itens">
                        ${Object.entries(abas).map(([k, [nome]]) => html`
                            <a href="#/crm/${k}" class="${k === aba ? 'ativo' : ''}" ${k === aba ? html`aria-current="page"` : ''}>${nome}</a>`)}
                    </div>
                </div>`)}
        </nav>
        <div data-aba-conteudo></div>`);
    const mod = await import(TODAS[aba][1] + '?v=9');
    await mod.tela(el.querySelector('[data-aba-conteudo]'), ctx);
}
