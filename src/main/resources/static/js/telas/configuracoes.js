// Configurações (rodapé do menu): agrupadas por assunto. Cada grupo tem suas sub-abas.
// Trocar de aba troca só o conteúdo (sem redesenhar a página), então a rolagem não volta ao começo.
// Endereços continuam os mesmos de antes: #/configuracoes/{aba}.
import { html, montar } from '../ui.js';
import { moduloLigado, temModulo } from '../perfil.js';

export async function tela(el, ctx) {
    const admin = ctx.eu.usuario.papel === 'ADMIN';
    const gestao = admin || ctx.eu.usuario.papel === 'GESTOR';
    // Sessão de suporte (aberta pelo Console Vantia): mostra também o que só a Vantia configura.
    const vantia = !!ctx.eu.suporteVantia;
    const leads = moduloLigado('leads');
    // [chave, nome, módulo, quem vê]
    const GRUPOS = [
        ['Empresa', [
            ['conta', 'Conta e funil', './empresa.js', admin],
        ]],
        ['Funil e vendas', [
            ['playbook', 'Playbook do funil', './funil-regras.js', gestao],
            ['perda', 'Motivos de perda', './motivos-perda.js', gestao],
            ['automacoes', 'Automações', './automacoes.js', gestao && temModulo('automacoes')],
        ]],
        ['Leads', [
            ['distribuicao', 'Distribuição', './distribuicao.js', gestao && leads],
            ['pontuacao', 'Pontuação', './pontuacao.js', gestao && leads],
        ]],
        ['Comunicação', [
            ['canais', 'WhatsApp e e-mail', './canais.js', admin && temModulo('whatsapp')],
            ['modelos', 'Modelos de mensagem', './modelos.js', gestao],
        ]],
        ['Meu perfil', [
            ['perfil', 'Meu perfil', './conta.js', true],
        ]],
        ['Vantia (suporte)', [
            ['personalizacao', 'Personalização', './personalizacao.js', vantia],
            ['campos', 'Campos personalizados', './campos.js', vantia],
            ['lojas', 'Lojas virtuais', './lojas.js', vantia && temModulo('lojas')],
            ['integracoes', 'API e planilhas', './integracoes.js', vantia && temModulo('integracoes')],
            ['auditoria', 'Auditoria', './auditoria.js', vantia],
        ]],
    ].map(([nome, abas]) => [nome, abas.filter(a => a[3])]).filter(([, abas]) => abas.length);
    const todas = GRUPOS.flatMap(([g, abas]) => abas.map(a => ({ chave: a[0], nome: a[1], mod: a[2], grupo: g })));
    const achar = chave => todas.find(a => a.chave === chave) || todas[0];

    montar(el, html`
        <div class="cabecalho"><div><h1>Configurações</h1>
            <p class="suave">${vantia ? 'Sessão de suporte: o grupo "Vantia (suporte)" só aparece para a equipe Vantia.' : admin ? 'Conta da empresa, funil, comunicação e o seu perfil.' : 'Seu nome, senha e avisos.'}</p></div></div>
        ${GRUPOS.length > 1 ? html`<div class="abas" role="tablist" data-grupos>
            ${GRUPOS.map(([g]) => html`<button role="tab" type="button" data-grupo="${g}">${g}</button>`)}</div>` : ''}
        <div class="abas-pilula sub-abas" role="tablist" data-sub></div>
        <div data-aba-conteudo></div>`);

    const conteudo = el.querySelector('[data-aba-conteudo]');
    const sub = el.querySelector('[data-sub]');
    let vez = 0;
    const abrir = async (chave, mudarEndereco) => {
        const aba = achar(chave);
        const minha = ++vez;
        if (mudarEndereco) history.pushState(null, '', '#/configuracoes/' + aba.chave); // não redesenha a página
        el.querySelectorAll('[data-grupo]').forEach(b => {
            const ativo = b.dataset.grupo === aba.grupo;
            b.setAttribute('aria-selected', ativo);
            // Só a barra rola (na horizontal) para mostrar o grupo escolhido; a página fica onde está.
            const barra = b.parentElement;
            if (ativo && (b.offsetLeft < barra.scrollLeft || b.offsetLeft + b.offsetWidth > barra.scrollLeft + barra.clientWidth)) {
                barra.scrollLeft = b.offsetLeft - (barra.clientWidth - b.offsetWidth) / 2;
            }
        });
        const abasDoGrupo = GRUPOS.find(([g]) => g === aba.grupo)[1];
        sub.hidden = abasDoGrupo.length < 2;
        montar(sub, html`${abasDoGrupo.map(a => html`<button role="tab" type="button" data-aba="${a[0]}" aria-selected="${a[0] === aba.chave}">${a[1]}</button>`)}`);
        // Segura a altura enquanto carrega: a página não encolhe e a rolagem não pula para o topo.
        conteudo.style.minHeight = conteudo.offsetHeight + 'px';
        montar(conteudo, html`<div class="carregando">Carregando…</div>`);
        const mod = await import(aba.mod + '?v=14');
        if (minha !== vez) return;
        await mod.tela(conteudo, ctx);
        conteudo.style.minHeight = '';
    };
    el.querySelectorAll('[data-grupo]').forEach(b => b.addEventListener('click', () => {
        const primeira = GRUPOS.find(([g]) => g === b.dataset.grupo)[1][0][0];
        abrir(primeira, true);
    }));
    sub.addEventListener('click', e => {
        const b = e.target.closest('[data-aba]');
        if (b) abrir(b.dataset.aba, true);
    });
    await abrir(ctx.params[0], false);
}
