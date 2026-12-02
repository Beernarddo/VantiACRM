// Configurações > Pontuação de leads (admin e gestor): a nota de 0 a 100 de cada lead, por regras
// (sem IA). Cada regra que o lead atende soma ou tira pontos.
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';

const OPERADORES = { PREENCHIDO: 'está preenchido', IGUAL: 'é igual a', CONTEM: 'contém' };

export async function tela(el) {
    const { regras, campos } = await api.get('/api/leads/pontuacao');
    let lista = regras.map(r => ({ ...r }));

    montar(el, html`
        <div class="cartao" style="max-width:880px">
            <h2>Pontuação de leads</h2>
            <p class="suave pequeno">A nota vai de 0 a 100 e aparece na lista de leads, que pode ser ordenada por ela. Exemplos:
                origem contém "Indicação" <strong>+40</strong>; e-mail preenchido <strong>+10</strong>; interesse contém "estudante" <strong>−30</strong>.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div data-regras></div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                    <button class="botao secundario" type="button" data-adicionar>+ Regra</button>
                    <button class="botao" type="submit">Salvar pontuação</button>
                </div>
            </form>
        </div>`);

    const caixa = el.querySelector('[data-regras]');
    const ler = () => caixa.querySelectorAll('.linha-regra').forEach((l, i) => {
        lista[i] = { campo: l.querySelector('[data-campo]').value, operador: l.querySelector('[data-op]').value,
            valor: l.querySelector('[data-valor]').value, pontos: Number(l.querySelector('[data-pontos]').value) };
    });
    const desenhar = () => montar(caixa, lista.length ? html`${lista.map((r, i) => html`
        <div class="linha-regra">
            <span class="suave pequeno">Se</span>
            <select data-campo aria-label="Campo da regra ${i + 1}">${campos.map(c => html`<option value="${c.chave}" ${c.chave === r.campo ? 'selected' : ''}>${c.nome}</option>`)}</select>
            <select data-op aria-label="Condição da regra ${i + 1}">${Object.entries(OPERADORES).map(([k, n]) => html`<option value="${k}" ${k === r.operador ? 'selected' : ''}>${n}</option>`)}</select>
            <input data-valor maxlength="120" value="${r.valor || ''}" placeholder="valor" aria-label="Valor da regra ${i + 1}" ${r.operador === 'PREENCHIDO' ? 'disabled' : ''}>
            <input data-pontos type="number" min="-100" max="100" value="${r.pontos}" aria-label="Pontos da regra ${i + 1}" class="pontos">
            <span class="suave pequeno">pontos</span>
            <button class="botao secundario mini" type="button" data-remover="${i}" aria-label="Remover regra ${i + 1}">Remover</button>
        </div>`)}`
        : html`<div class="vazio"><strong>Sem regras</strong>Os leads ficam sem nota até você criar a primeira regra.</div>`);
    caixa.addEventListener('change', e => { if (e.target.matches('[data-op]')) { ler(); desenhar(); } });
    caixa.addEventListener('click', e => {
        const b = e.target.closest('[data-remover]'); if (!b) return;
        ler(); lista.splice(Number(b.dataset.remover), 1); desenhar();
    });
    el.querySelector('[data-adicionar]').addEventListener('click', () => {
        ler(); lista.push({ campo: campos[0].chave, operador: 'CONTEM', valor: '', pontos: 10 }); desenhar();
    });
    aoEnviar(el.querySelector('form'), async () => {
        ler();
        lista = (await api.put('/api/leads/pontuacao', lista)).map(r => ({ ...r }));
        desenhar();
        aviso('Pontuação salva. As notas já valem para todos os leads.');
    });
    desenhar();
}
