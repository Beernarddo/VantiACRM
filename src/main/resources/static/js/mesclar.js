// "Mesclar duplicado" (gestão): escolhe o cadastro repetido e junta tudo dele neste cliente.
import { api } from './api.js';
import { html, montar, modal, aviso } from './ui.js';
import { cnpjFmt, confirmar } from './comum.js';

export function mesclar(principal) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Mesclar cadastro duplicado</h2>
            <p class="suave">Busque o cadastro repetido. Contatos, oportunidades, atividades, leads, relacionamento e anexos dele
                passam para <strong>${principal.nome}</strong>, e o repetido é apagado.</p>
            <div class="campo"><label for="mz-q">Buscar cliente</label><input id="mz-q" type="search" placeholder="Nome, CNPJ ou telefone" autocomplete="off"></div>
            <div data-resultados></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button></div>`);
        const caixa = el.querySelector('[data-resultados]');
        let t;
        const buscar = async q => {
            if (q.trim().length < 2) { montar(caixa, html``); return; }
            const r = await api.get('/api/organizacoes?tamanho=10&q=' + encodeURIComponent(q));
            const itens = (r.itens || r).filter(x => x.id !== principal.id);
            montar(caixa, itens.length ? html`<ul class="atividades">${itens.map(x => html`
                <li class="atividade"><div class="corpo"><strong>${x.nome}</strong>
                    <div class="suave pequeno">${[cnpjFmt(x.documento), x.cidade, x.responsavel?.nome].filter(Boolean).join(' · ') || '—'}</div></div>
                    <button class="botao mini" type="button" data-juntar="${x.id}">Juntar aqui</button></li>`)}</ul>`
                : html`<p class="suave">Nenhum outro cadastro encontrado.</p>`);
            caixa.querySelectorAll('[data-juntar]').forEach(b => b.addEventListener('click', async () => {
                const dup = itens.find(x => String(x.id) === b.dataset.juntar);
                if (!await confirmar('Mesclar cadastros', `"${dup.nome}" será juntado em "${principal.nome}" e apagado. Não dá para desfazer.`, 'Mesclar', true)) return;
                try {
                    const r = await api.post(`/api/organizacoes/${principal.id}/mesclar`, { duplicadoId: dup.id });
                    fechar();
                    aviso(`Mesclado: ${r.contatos} contato(s), ${r.oportunidades} oportunidade(s), ${r.atividades} atividade(s), ${r.anexos} anexo(s).`);
                    resolve(true);
                } catch (e) { aviso(e.message, 'erro'); }
            }));
        };
        el.querySelector('#mz-q').addEventListener('input', e => { clearTimeout(t); t = setTimeout(() => buscar(e.target.value).catch(err => aviso(err.message, 'erro')), 250); });
        el.querySelector('#mz-q').focus();
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
    });
}
