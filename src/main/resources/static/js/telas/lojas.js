// Configurações › Lojas virtuais (admin): Shopify, WooCommerce e Nuvemshop mandam cada pedido para o funil.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso, dataHora } from '../ui.js';
import { confirmar, reais } from '../comum.js';

const NOMES = { SHOPIFY: 'Shopify', WOOCOMMERCE: 'WooCommerce', NUVEMSHOP: 'Nuvemshop' };
const RESULTADO = {
    CRIADA: ['Oportunidade criada', 'verde'], ATUALIZADA: ['Atualizada', ''], GANHA: ['Venda ganha', 'verde'],
    PERDIDA: ['Cancelado (perdida)', 'ambar'], IGNORADO: ['Ignorado', 'cinza'], ERRO: ['Erro', 'vermelho'],
};
const PASSOS = {
    SHOPIFY: html`<ol class="pequeno">
        <li>No admin da Shopify: <strong>Configurações › Notificações › Webhooks</strong> (fim da página).</li>
        <li>Crie webhooks em formato <strong>JSON</strong> com a URL abaixo para os eventos: <em>Criação de pedido</em>, <em>Pagamento do pedido</em>,
            <em>Atualização do pedido</em> e <em>Cancelamento do pedido</em>.</li>
        <li>Copie a chave que aparece em "Seus webhooks serão assinados com…" e cole aqui como <strong>segredo</strong>.</li></ol>`,
    WOOCOMMERCE: html`<ol class="pequeno">
        <li>No WordPress: <strong>WooCommerce › Configurações › Avançado › Webhooks › Adicionar webhook</strong>.</li>
        <li>Crie dois: tópico <em>Pedido criado</em> e <em>Pedido atualizado</em>, status Ativo, URL de entrega abaixo.</li>
        <li>Invente um <strong>segredo</strong> (uma senha longa), use o mesmo nos dois webhooks e aqui.</li></ol>`,
    NUVEMSHOP: html`<ol class="pequeno">
        <li>No Portal de Parceiros da Nuvemshop, crie um app e instale na sua loja: anote o <strong>ID da loja</strong> (user_id) e o
            <strong>token de acesso</strong>.</li>
        <li>O <strong>segredo</strong> é o <em>Client Secret</em> do app.</li>
        <li>Cadastre os webhooks <em>order/created</em>, <em>order/paid</em> e <em>order/cancelled</em> com a URL abaixo (pela API ou pelo app).</li></ol>`,
};

export async function tela(el, ctx) {
    const [lojas, etapas, pessoas] = await Promise.all([api.get('/api/lojas'), api.get('/api/funil/etapas'), api.get('/api/usuarios/resumo')]);
    montar(el, html`
        <div class="cartao" style="max-width:980px">
            <div class="cabecalho" style="margin-bottom:8px">
                <div><h2 style="margin:0">Lojas virtuais</h2>
                    <p class="suave pequeno" style="margin:4px 0 0">Cada pedido da loja vira uma oportunidade: entra na etapa escolhida, vira <strong>venda ganha</strong>
                        quando é pago e <strong>perdida</strong> se for cancelado. O cliente vira contato (achado pelo e-mail ou telefone, sem duplicar).</p></div>
                <button class="botao" type="button" data-nova>Conectar loja</button>
            </div>
            ${lojas.length ? lojas.map(l => html`
                <section class="loja-cartao">
                    <header>
                        <div><strong>${l.nome}</strong> <span class="selo">${NOMES[l.plataforma]}</span>
                            ${l.ativo ? html`<span class="selo verde">Recebendo</span>` : html`<span class="selo cinza">Pausada</span>`}
                            <div class="suave pequeno">${l.pedidos} pedido(s)${l.ultimoPedidoEm ? ' · último ' + dataHora(l.ultimoPedidoEm) : ''} ·
                                entra em ${l.etapa?.nome || 'primeira etapa'} · ${l.responsavel ? 'para ' + l.responsavel.nome : 'rodízio de leads (ou quem conectou)'}
                                ${l.ganharQuandoPago ? '' : ' · pago não vira ganha'}</div></div>
                        <div class="acoes">
                            <button class="botao secundario mini" type="button" data-editar="${l.id}">Editar</button>
                            <button class="botao secundario mini" type="button" data-pausar="${l.id}">${l.ativo ? 'Pausar' : 'Retomar'}</button>
                            <button class="botao perigo mini" type="button" data-remover="${l.id}">Remover</button>
                        </div>
                    </header>
                    <div class="webhook-caixa"><div class="pequeno suave">URL do webhook (clique para copiar)</div><code data-copia>${l.webhookUrl}</code></div>
                    ${l.eventos.length ? html`
                        <div class="tabela-rolagem"><table class="tabela-dados">
                            <thead><tr><th>Recebido</th><th>Pedido</th><th>Evento</th><th>Resultado</th><th>Detalhe</th></tr></thead>
                            <tbody>${l.eventos.map(e => html`<tr>
                                <td style="white-space:nowrap">${dataHora(e.recebidoEm)}</td>
                                <td>${e.oportunidadeId ? html`<a href="#/oportunidade/${e.oportunidadeId}">${e.pedido || '—'}</a>` : e.pedido || '—'}</td>
                                <td class="suave">${e.evento || '—'}</td>
                                <td><span class="selo ${RESULTADO[e.resultado][1]}">${RESULTADO[e.resultado][0]}</span></td>
                                <td class="pequeno">${e.detalhe || ''}</td></tr>`)}</tbody>
                        </table></div>` : html`<p class="suave pequeno">Nenhum pedido recebido ainda. Faça um pedido de teste na loja para conferir.</p>`}
                </section>`) : html`<div class="vazio"><strong>Nenhuma loja conectada</strong>Conecte a Shopify, o WooCommerce ou a Nuvemshop para os pedidos entrarem no funil sozinhos.</div>`}
        </div>`);

    const achar = id => lojas.find(l => l.id === Number(id));
    el.querySelector('[data-nova]').addEventListener('click', () => formLoja(el, ctx, null, etapas, pessoas));
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', () => formLoja(el, ctx, achar(b.dataset.editar), etapas, pessoas)));
    el.querySelectorAll('[data-pausar]').forEach(b => b.addEventListener('click', async () => {
        const l = achar(b.dataset.pausar);
        await api.put('/api/lojas/' + l.id, { ...corpo(l), ativo: !l.ativo });
        aviso(l.ativo ? 'Loja pausada: os pedidos não entram até retomar.' : 'Loja retomada.');
        tela(el, ctx);
    }));
    el.querySelectorAll('[data-remover]').forEach(b => b.addEventListener('click', async () => {
        const l = achar(b.dataset.remover);
        if (!await confirmar('Remover ' + l.nome + '?', 'Os pedidos param de entrar. As oportunidades já criadas continuam no funil.', 'Remover', true)) return;
        await api.del('/api/lojas/' + l.id);
        tela(el, ctx);
    }));
    el.querySelectorAll('[data-copia]').forEach(c => c.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(c.textContent); aviso('Copiado.'); } catch { }
    }));
}

const corpo = l => ({ plataforma: l.plataforma, nome: l.nome, etapaId: l.etapa?.id || null, responsavelId: l.responsavel?.id || null,
    ganharQuandoPago: l.ganharQuandoPago, lojaId: l.lojaId });

function formLoja(el, ctx, l, etapas, pessoas) {
    const { el: m, fechar } = modal(html`
        <h2>${l ? 'Editar ' + l.nome : 'Conectar loja virtual'}</h2>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="lj-plat">Plataforma</label>
                    <select id="lj-plat" name="plataforma" ${l ? 'disabled' : ''}>${Object.entries(NOMES).map(([k, n]) => html`<option value="${k}" ${k === l?.plataforma ? 'selected' : ''}>${n}</option>`)}</select></div>
                <div class="campo"><label for="lj-nome">Nome</label><input id="lj-nome" name="nome" maxlength="80" value="${l?.nome || ''}" placeholder="Ex.: Loja online" required></div>
            </div>
            <details class="passos" open><summary>Como ligar</summary><div data-passos></div></details>
            <div class="campo"><label for="lj-seg">Segredo do webhook</label>
                <input id="lj-seg" name="segredo" type="password" autocomplete="off" placeholder="${l?.segredoFinal ? 'guardado ' + l.segredoFinal + ' (vazio = manter)' : ''}"></div>
            <div class="grade-2 compacta" data-nuvem>
                <div class="campo"><label for="lj-id">ID da loja</label><input id="lj-id" name="lojaId" inputmode="numeric" value="${l?.lojaId || ''}"></div>
                <div class="campo"><label for="lj-tok">Token de acesso</label><input id="lj-tok" name="token" type="password" autocomplete="off"
                    placeholder="${l?.temToken ? 'guardado (vazio = manter)' : ''}"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="lj-etapa">Pedido novo entra em</label>
                    <select id="lj-etapa" name="etapaId"><option value="">Primeira etapa do funil</option>
                        ${etapas.map(e => html`<option value="${e.id}" ${e.id === l?.etapa?.id ? 'selected' : ''}>${e.nome}</option>`)}</select></div>
                <div class="campo"><label for="lj-resp">Responsável</label>
                    <select id="lj-resp" name="responsavelId"><option value="">Rodízio de leads (ou quem conectou)</option>
                        ${pessoas.map(p => html`<option value="${p.id}" ${p.id === l?.responsavel?.id ? 'selected' : ''}>${p.nome}</option>`)}</select></div>
            </div>
            <label class="linha-check"><input type="checkbox" name="ganharQuandoPago" value="true" ${!l || l.ganharQuandoPago ? 'checked' : ''}>
                Pedido pago vira venda ganha automaticamente</label>
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                <button class="botao" type="submit">${l ? 'Salvar' : 'Conectar'}</button>
            </div>
        </form>`);
    const form = m.querySelector('form');
    const ajustar = () => {
        const p = form.plataforma.value;
        m.querySelector('[data-nuvem]').hidden = p !== 'NUVEMSHOP';
        montar(m.querySelector('[data-passos]'), PASSOS[p]);
        m.querySelector('label[for=lj-seg]').textContent = p === 'NUVEMSHOP' ? 'Client Secret do app' : 'Segredo do webhook';
    };
    form.plataforma.addEventListener('change', ajustar);
    ajustar();
    aoEnviar(form, async d => {
        const dados = {
            plataforma: l?.plataforma || d.plataforma, nome: d.nome, segredo: d.segredo, token: d.token, lojaId: d.lojaId,
            etapaId: d.etapaId ? Number(d.etapaId) : null, responsavelId: d.responsavelId ? Number(d.responsavelId) : null,
            ganharQuandoPago: d.ganharQuandoPago === 'true',
        };
        if (l) await api.put('/api/lojas/' + l.id, dados); else await api.post('/api/lojas', dados);
        fechar();
        aviso(l ? 'Loja salva.' : 'Loja conectada. Agora cadastre a URL do webhook na plataforma.');
        tela(el, ctx);
    });
}
