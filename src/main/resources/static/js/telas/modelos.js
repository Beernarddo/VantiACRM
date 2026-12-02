// Configurações > Modelos de mensagem (admin e gestor): textos prontos de WhatsApp e e-mail.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso } from '../ui.js';
import { confirmar } from '../comum.js';
import { esquecerModelos, VARIAVEIS, preencher } from '../mensagem.js?v=1';

const CANAIS = { WHATSAPP: 'WhatsApp', EMAIL: 'E-mail' };

export async function tela(el, ctx) {
    const lista = await api.get('/api/modelos');
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <p class="suave" style="margin:0">Textos prontos que a equipe usa nos botões de WhatsApp e e-mail da ficha do cliente.
                O envio fica registrado sozinho no relacionamento.</p>
            <button class="botao" type="button" data-novo>Novo modelo</button>
        </div>
        <div class="grade-2" style="align-items:start">
            ${Object.entries(CANAIS).map(([canal, nome]) => {
                const doCanal = lista.filter(m => m.canal === canal);
                return html`<section class="cartao"><h2>${nome}</h2>
                    ${doCanal.length ? html`<ul class="atividades">${doCanal.map(m => html`
                        <li class="atividade"><div class="corpo"><strong>${m.nome}</strong>
                            <div class="suave pequeno" style="white-space:pre-wrap">${m.assunto ? m.assunto + ' — ' : ''}${m.corpo.length > 140 ? m.corpo.slice(0, 140) + '…' : m.corpo}</div></div>
                            <button class="botao secundario mini" type="button" data-editar="${m.id}">Editar</button>
                            <button class="botao perigo mini" type="button" data-remover="${m.id}">Remover</button></li>`)}</ul>`
                        : html`<p class="suave">Nenhum modelo.</p>`}</section>`;
            })}
        </div>`);
    const recarregar = () => { esquecerModelos(); return tela(el, ctx); };
    el.querySelector('[data-novo]').addEventListener('click', async () => { if (await formModelo(ctx)) recarregar(); });
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', async () => {
        if (await formModelo(ctx, lista.find(m => String(m.id) === b.dataset.editar))) recarregar();
    }));
    el.querySelectorAll('[data-remover]').forEach(b => b.addEventListener('click', async () => {
        const m = lista.find(x => String(x.id) === b.dataset.remover);
        if (!await confirmar('Remover modelo', `"${m.nome}" deixa de aparecer para a equipe.`, 'Remover', true)) return;
        try { await api.del('/api/modelos/' + m.id); aviso('Modelo removido.'); recarregar(); }
        catch (e) { aviso(e.message, 'erro'); }
    }));
}

function formModelo(ctx, m) {
    const exemplo = { nome: 'Maria Souza', empresa: 'Hotel Azul', vendedor: ctx.eu.usuario.nome, minhaEmpresa: ctx.eu.empresa.nome };
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${m ? 'Editar modelo' : 'Novo modelo'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="mo-canal">Canal</label><select id="mo-canal" name="canal">
                        ${Object.entries(CANAIS).map(([k, n]) => html`<option value="${k}" ${k === m?.canal ? 'selected' : ''}>${n}</option>`)}</select></div>
                    <div class="campo"><label for="mo-nome">Nome do modelo</label><input id="mo-nome" name="nome" maxlength="80" required value="${m?.nome || ''}" placeholder="Ex.: Primeiro contato"></div>
                </div>
                <div class="campo" data-assunto><label for="mo-assunto">Assunto do e-mail</label><input id="mo-assunto" name="assunto" maxlength="160" value="${m?.assunto || ''}"></div>
                <div class="campo"><label for="mo-corpo">Mensagem</label><textarea id="mo-corpo" name="corpo" rows="7" maxlength="4000" required>${m?.corpo || ''}</textarea>
                    <div class="dica">Variáveis: ${Object.entries(VARIAVEIS).map(([v, d]) => html`<button class="link" type="button" data-var="${v}" title="${d}">${v}</button> `)}</div></div>
                <div class="campo"><span class="rotulo">Prévia</span><div class="previa-msg" data-previa></div></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        const form = el.querySelector('form');
        const ajustar = () => {
            el.querySelector('[data-assunto]').style.display = form.canal.value === 'EMAIL' ? '' : 'none';
            el.querySelector('[data-previa]').textContent = preencher(form.corpo.value, exemplo) || '—';
        };
        form.addEventListener('input', ajustar);
        form.canal.addEventListener('change', ajustar);
        el.querySelectorAll('[data-var]').forEach(b => b.addEventListener('click', () => {
            const t = form.corpo, i = t.selectionStart ?? t.value.length;
            t.value = t.value.slice(0, i) + b.dataset.var + t.value.slice(t.selectionEnd ?? i);
            t.focus(); ajustar();
        }));
        ajustar();
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(form, async d => {
            const corpo = { canal: d.canal, nome: d.nome, assunto: d.assunto, corpo: d.corpo };
            if (m) await api.put('/api/modelos/' + m.id, corpo); else await api.post('/api/modelos', corpo);
            fechar();
            aviso('Modelo salvo.');
            resolve(true);
        });
    });
}
