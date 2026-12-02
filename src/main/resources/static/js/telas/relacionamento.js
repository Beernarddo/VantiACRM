// Relacionamento (o "Pós Venda" do Nexo): Carteira de clientes e Contatos dos clientes.
import { html, montar } from '../ui.js';

const ABAS = { carteira: ['Carteira', './crm-carteira.js'], contatos: ['Contatos', './contatos.js'] };

export async function tela(el, ctx) {
    const aba = ABAS[ctx.params[0]] ? ctx.params[0] : 'carteira';
    montar(el, html`
        <nav class="submenu-crm" aria-label="Relacionamento">
            <div class="submenu-grupo">
                <span class="submenu-titulo">Relacionamento</span>
                <div class="submenu-itens">
                    ${Object.entries(ABAS).map(([k, [nome]]) => html`
                        <a href="#/relacionamento/${k}" class="${k === aba ? 'ativo' : ''}" ${k === aba ? html`aria-current="page"` : ''}>${nome}</a>`)}
                </div>
            </div>
        </nav>
        <div data-aba-conteudo></div>`);
    const mod = await import(ABAS[aba][1] + '?v=8');
    await mod.tela(el.querySelector('[data-aba-conteudo]'), ctx);
}
