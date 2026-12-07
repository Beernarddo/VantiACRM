// Configurações › Auditoria (admin): quem fez o quê na conta (logins, senhas, usuários, exclusões,
// configurações, acesso do suporte da Vantia).
import { api } from '../api.js';
import { html, montar, aoEnviar, dataHora } from '../ui.js';

const f = { acao: '', de: '', ate: '', pagina: 0 };

export async function tela(el, ctx) {
    const qs = new URLSearchParams();
    if (f.acao) qs.set('acao', f.acao);
    if (f.de) qs.set('de', f.de);
    if (f.ate) qs.set('ate', f.ate);
    qs.set('pagina', f.pagina);
    const [acoes, r] = await Promise.all([api.get('/api/auditoria/acoes'), api.get('/api/auditoria?' + qs)]);
    const alerta = a => ['LOGIN_FALHOU', 'LOGIN_2FA_FALHOU', 'EXCLUSAO', 'VANTIA_ACESSO', '2FA_DESATIVADA'].includes(a);

    montar(el, html`
        <div class="cartao">
            <h2>Auditoria</h2>
            <p class="suave pequeno">Registro de quem fez o quê na conta: entradas, senhas erradas, usuários, exclusões, configurações e
                acesso do suporte da Vantia. Ninguém consegue apagar estes registros.</p>
            <form class="filtros-linha" data-filtro>
                <select name="acao" aria-label="Ação"><option value="">Todas as ações</option>
                    ${Object.entries(acoes).map(([k, n]) => html`<option value="${k}" ${k === f.acao ? 'selected' : ''}>${n}</option>`)}</select>
                <input type="date" name="de" value="${f.de}" aria-label="De">
                <input type="date" name="ate" value="${f.ate}" aria-label="Até">
                <button class="botao secundario" type="submit">Filtrar</button>
            </form>
            ${r.itens.length ? html`
            <div class="tabela-rolagem"><table class="tabela-dados">
                <thead><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>Detalhe</th><th class="opcional">IP</th></tr></thead>
                <tbody>${r.itens.map(a => html`
                    <tr>
                        <td style="white-space:nowrap">${dataHora(a.em)}</td>
                        <td>${a.usuarioNome || '—'}</td>
                        <td><span class="selo ${alerta(a.acao) ? 'ambar' : ''}">${a.acaoNome}</span></td>
                        <td>${a.detalhe || html`<span class="suave">—</span>`}</td>
                        <td class="opcional suave">${a.ip || '—'}</td>
                    </tr>`)}</tbody>
            </table></div>
            <div class="botoes" style="justify-content:space-between;align-items:center">
                <span class="suave pequeno">${r.total} registro(s) · página ${r.pagina + 1} de ${Math.max(1, r.totalPaginas)}</span>
                <span>
                    <button class="botao secundario mini" type="button" data-pag="-1" ${r.pagina === 0 ? 'disabled' : ''}>Mais recentes</button>
                    <button class="botao secundario mini" type="button" data-pag="1" ${r.pagina + 1 >= r.totalPaginas ? 'disabled' : ''}>Mais antigos</button>
                </span>
            </div>` : html`<div class="vazio"><strong>Nada registrado${f.acao || f.de || f.ate ? ' com esses filtros' : ''}</strong>Os registros começam a partir desta versão.</div>`}
        </div>`);
    aoEnviar(el.querySelector('[data-filtro]'), async d => { Object.assign(f, d, { pagina: 0 }); await tela(el, ctx); });
    el.querySelectorAll('[data-pag]').forEach(b => b.addEventListener('click', () => { f.pagina += Number(b.dataset.pag); tela(el, ctx); }));
}
