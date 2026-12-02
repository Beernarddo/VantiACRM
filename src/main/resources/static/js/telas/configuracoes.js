// Configurações (rodapé do menu, como no Nexo): conta da empresa e etapas (admin) e meu perfil.
import { html, montar } from '../ui.js';
import { moduloLigado } from '../perfil.js';

export async function tela(el, ctx) {
    const admin = ctx.eu.usuario.papel === 'ADMIN';
    const gestor = ctx.eu.usuario.papel === 'GESTOR';
    const ABAS = {
        ...(admin ? { conta: ['Conta e funil', './empresa.js'], personalizacao: ['Personalização', './personalizacao.js'], campos: ['Campos personalizados', './campos.js'] } : {}),
        ...(admin || gestor ? {
            playbook: ['Playbook do funil', './funil-regras.js'], perda: ['Motivos de perda', './motivos-perda.js'],
            modelos: ['Modelos de mensagem', './modelos.js'], automacoes: ['Automações', './automacoes.js'],
            ...(moduloLigado('leads') ? { distribuicao: ['Distribuição de leads', './distribuicao.js'], pontuacao: ['Pontuação de leads', './pontuacao.js'] } : {}),
        } : {}),
        ...(admin ? { integracoes: ['Integrações', './integracoes.js'] } : {}),
        perfil: ['Meu perfil', './conta.js'],
    };
    const aba = ABAS[ctx.params[0]] ? ctx.params[0] : Object.keys(ABAS)[0];

    montar(el, html`
        <div class="cabecalho"><div><h1>Configurações</h1>
            <p class="suave">${admin ? 'Dados da sua conta no Vantia CRM, etapas do funil e o seu perfil.' : 'Seu nome e sua senha.'}</p></div></div>
        ${Object.keys(ABAS).length > 1 ? html`
            <div class="abas" role="tablist">
                ${Object.entries(ABAS).map(([k, [nome]]) => html`
                    <button role="tab" type="button" aria-selected="${k === aba}" data-aba="${k}">${nome}</button>`)}
            </div>` : ''}
        <div data-aba-conteudo></div>`);

    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('configuracoes/' + b.dataset.aba)));
    const mod = await import(ABAS[aba][1] + '?v=11');
    await mod.tela(el.querySelector('[data-aba-conteudo]'), ctx);
}
