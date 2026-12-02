// Configurações > Campos personalizados (admin): campos próprios para clientes, contatos, leads e oportunidades.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso } from '../ui.js';
import { esquecerCampos, confirmar } from '../comum.js';

const ENTIDADES = { CLIENTE: 'Clientes', CONTATO: 'Contatos', LEAD: 'Leads', OPORTUNIDADE: 'Oportunidades' };
const TIPOS = { TEXTO: 'Texto', NUMERO: 'Número', DATA: 'Data', LISTA: 'Lista de opções', SIM_NAO: 'Sim / Não' };

export async function tela(el, ctx) {
    const campos = await api.get('/api/campos');
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <p class="suave" style="margin:0">Crie os campos que o seu negócio precisa (ex.: "Velocidade contratada", "Nº de linhas", "Data da visita").
                Eles aparecem nos formulários e nas fichas.</p>
            <button class="botao" type="button" data-novo>Novo campo</button>
        </div>
        <div class="grade-2" style="align-items:start">
            ${Object.entries(ENTIDADES).map(([ent, nome]) => {
                const lista = campos.filter(c => c.entidade === ent);
                return html`
                    <section class="cartao">
                        <h2>${nome}</h2>
                        ${lista.length ? html`<ul class="atividades">${lista.map(c => html`
                            <li class="atividade"><div class="corpo">
                                <strong>${c.nome}</strong>${c.obrigatorio ? html` <span class="selo ambar">obrigatório</span>` : ''}
                                <div class="suave pequeno">${TIPOS[c.tipo]}${c.tipo === 'LISTA' ? ': ' + c.opcoes.join(', ') : ''}</div>
                            </div>
                            <button class="botao secundario mini" type="button" data-editar="${c.id}">Editar</button>
                            <button class="botao perigo mini" type="button" data-remover="${c.id}">Remover</button></li>`)}</ul>`
                            : html`<p class="suave">Nenhum campo extra.</p>`}
                    </section>`;
            })}
        </div>`);

    const recarregar = () => { esquecerCampos(); return tela(el, ctx); };
    el.querySelector('[data-novo]').addEventListener('click', async () => { if (await formCampo()) recarregar(); });
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', async () => {
        if (await formCampo(campos.find(c => String(c.id) === b.dataset.editar))) recarregar();
    }));
    el.querySelectorAll('[data-remover]').forEach(b => b.addEventListener('click', async () => {
        const c = campos.find(x => String(x.id) === b.dataset.remover);
        if (!await confirmar('Remover campo', `"${c.nome}" sai dos formulários e das fichas. Os valores já preenchidos ficam guardados.`, 'Remover', true)) return;
        try { await api.del('/api/campos/' + c.id); aviso('Campo removido.'); recarregar(); }
        catch (e) { aviso(e.message, 'erro'); }
    }));
}

function formCampo(c) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${c ? 'Editar campo' : 'Novo campo'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="cp-ent">Onde aparece</label>
                        <select id="cp-ent" name="entidade" ${c ? 'disabled' : ''}>${Object.entries(ENTIDADES).map(([k, n]) => html`<option value="${k}" ${k === c?.entidade ? 'selected' : ''}>${n}</option>`)}</select></div>
                    <div class="campo"><label for="cp-tipo">Tipo</label>
                        <select id="cp-tipo" name="tipo" ${c ? 'disabled' : ''}>${Object.entries(TIPOS).map(([k, n]) => html`<option value="${k}" ${k === c?.tipo ? 'selected' : ''}>${n}</option>`)}</select></div>
                </div>
                <div class="campo"><label for="cp-nome">Nome do campo</label><input id="cp-nome" name="nome" maxlength="60" required value="${c?.nome || ''}"></div>
                <div class="campo" data-opcoes><label for="cp-op">Opções (uma por linha)</label><textarea id="cp-op" name="opcoes" rows="4">${(c?.opcoes || []).join('\n')}</textarea></div>
                <label class="tipo" style="margin-bottom:12px"><input type="checkbox" name="obrigatorio" value="true" ${c?.obrigatorio ? 'checked' : ''}><span>Obrigatório</span></label>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        const form = el.querySelector('form');
        const ajustar = () => { el.querySelector('[data-opcoes]').style.display = form.querySelector('#cp-tipo').value === 'LISTA' ? '' : 'none'; };
        form.querySelector('#cp-tipo').addEventListener('change', ajustar);
        ajustar();
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(form, async d => {
            const corpo = { entidade: c?.entidade || d.entidade, tipo: c?.tipo || d.tipo, nome: d.nome, opcoes: d.opcoes, obrigatorio: d.obrigatorio === 'true' };
            if (c) await api.put('/api/campos/' + c.id, corpo); else await api.post('/api/campos', corpo);
            fechar();
            aviso('Campo salvo.');
            resolve(true);
        });
    });
}
