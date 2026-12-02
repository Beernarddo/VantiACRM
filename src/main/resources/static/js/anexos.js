// Bloco "Anexos" das fichas (cliente e oportunidade): enviar, baixar e apagar arquivos.
import { api } from './api.js';
import { html, montar, aviso, dataHora } from './ui.js';
import { confirmar } from './comum.js';

const tamanho = n => n < 1024 ? n + ' B' : n < 1048576 ? Math.round(n / 1024) + ' KB' : (n / 1048576).toFixed(1).replace('.', ',') + ' MB';
const MAX = 5 * 1024 * 1024;

/** alvo = { organizacaoId } ou { oportunidadeId }. */
export async function blocoAnexos(caixa, ctx, alvo) {
    const [param, valor] = Object.entries(alvo)[0];
    const lista = await api.get(`/api/anexos?${param}=${valor}`);
    const pode = a => ctx.eu.usuario.papel !== 'VENDEDOR' || a.usuarioId === ctx.eu.usuario.id;
    montar(caixa, html`
        <div class="cabecalho" style="margin-bottom:8px"><h3 style="margin:0">Anexos</h3>
            <label class="botao secundario mini" style="cursor:pointer">+ Arquivo
                <input type="file" data-arquivo hidden></label></div>
        ${lista.length ? html`<ul class="anexos">${lista.map(a => html`
            <li><button class="link" type="button" data-baixar="${a.id}" title="Baixar">📎 ${a.nome}</button>
                <small class="suave">${tamanho(a.tamanho)} · ${a.usuarioNome} · ${dataHora(a.criadoEm)}</small>
                ${pode(a) ? html`<button class="link perigo" type="button" data-apagar="${a.id}" aria-label="Apagar ${a.nome}">apagar</button>` : ''}</li>`)}</ul>`
            : html`<p class="suave pequeno">Contrato, proposta assinada, fotos… até 5 MB por arquivo.</p>`}`);

    const recarregar = () => blocoAnexos(caixa, ctx, alvo);
    caixa.querySelector('[data-arquivo]').addEventListener('change', async e => {
        const f = e.target.files[0];
        if (!f) return;
        if (f.size > MAX) { aviso('Arquivo maior que 5 MB.', 'erro'); return; }
        try { await api.enviarArquivo(`/api/anexos?${param}=${valor}`, f); aviso('Arquivo anexado.'); recarregar(); }
        catch (err) { aviso(err.message, 'erro'); }
    });
    caixa.querySelectorAll('[data-baixar]').forEach(b => b.addEventListener('click', async () => {
        const a = lista.find(x => String(x.id) === b.dataset.baixar);
        try { await api.baixar(`/api/anexos/${a.id}/arquivo`, a.nome); } catch (err) { aviso(err.message, 'erro'); }
    }));
    caixa.querySelectorAll('[data-apagar]').forEach(b => b.addEventListener('click', async () => {
        const a = lista.find(x => String(x.id) === b.dataset.apagar);
        if (!await confirmar('Apagar anexo', `"${a.nome}" será apagado.`, 'Apagar', true)) return;
        try { await api.del('/api/anexos/' + a.id); aviso('Anexo apagado.'); recarregar(); } catch (err) { aviso(err.message, 'erro'); }
    }));
}
