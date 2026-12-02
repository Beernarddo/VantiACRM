// Configurações > Distribuição de leads (admin e gestor): rodízio automático. Lead novo que chega
// sem responsável (cadastrado pela gestão com "Rodízio automático", importado ou da integração) vai
// para o próximo da fila da primeira regra que servir.
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';


const CAMPOS = { '': 'Qualquer lead', ORIGEM: 'Origem contém', CAMPANHA: 'Campanha contém', INTERESSE: 'Interesse contém' };

export async function tela(el) {
    // Lista fresca (não a do cache): quem acabou de entrar na equipe já aparece na fila.
    const [regras, pessoas] = await Promise.all([api.get('/api/distribuicao'), api.get('/api/usuarios/resumo')]);
    let lista = regras.map(r => ({ ...r, campo: r.campo || '' }));
    const nome = id => pessoas.find(p => p.id === id)?.nome || 'usuário removido';

    montar(el, html`
        <div class="cartao" style="max-width:880px">
            <h2>Rodízio de leads</h2>
            <p class="suave pequeno">Vale para lead novo <strong>sem responsável escolhido</strong>: cadastrado pela gestão com "Rodízio automático",
                importado de planilha ou recebido pela integração. O vendedor que cadastra continua dono do próprio lead.
                As regras são lidas de cima para baixo; a primeira que servir escolhe a fila, e o lead vai para o próximo da fila.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div data-regras></div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                    <button class="botao secundario" type="button" data-adicionar>+ Regra</button>
                    <button class="botao" type="submit">Salvar rodízio</button>
                </div>
            </form>
        </div>`);

    const caixa = el.querySelector('[data-regras]');
    const ler = () => caixa.querySelectorAll('.regra-dist').forEach((l, i) => {
        lista[i].campo = l.querySelector('[data-campo]').value;
        lista[i].valor = l.querySelector('[data-valor]').value;
        lista[i].ativo = l.querySelector('[data-ativo]').checked;
        lista[i].usuarios = [...l.querySelectorAll('[data-pessoa]:checked')].map(x => Number(x.value));
    });
    const desenhar = () => montar(caixa, lista.length ? html`${lista.map((r, i) => html`
        <fieldset class="regra-dist">
            <legend>Regra ${i + 1}${r.ultimoUsuarioId ? html` <span class="suave pequeno">· último a receber: ${nome(r.ultimoUsuarioId)}</span>` : ''}</legend>
            <div class="linha-regra">
                <select data-campo aria-label="Condição da regra ${i + 1}">${Object.entries(CAMPOS).map(([k, n]) => html`<option value="${k}" ${k === r.campo ? 'selected' : ''}>${n}</option>`)}</select>
                <input data-valor maxlength="80" value="${r.valor || ''}" placeholder="Ex.: Site" aria-label="Valor da condição" ${r.campo ? '' : 'disabled'}>
                <label class="tipo"><input type="checkbox" data-ativo ${r.ativo !== false ? 'checked' : ''}><span>Ativa</span></label>
                <button class="botao secundario mini" type="button" data-subir="${i}" ${i === 0 ? 'disabled' : ''} aria-label="Subir regra">▲</button>
                <button class="botao secundario mini" type="button" data-remover="${i}">Remover</button>
            </div>
            <div class="suave pequeno" style="margin:8px 0 4px">Fila (recebem um de cada vez):</div>
            <div class="caixas">${pessoas.map(p => html`
                <label class="tipo"><input type="checkbox" data-pessoa value="${p.id}" ${(r.usuarios || []).includes(p.id) ? 'checked' : ''}><span>${p.nome}</span></label>`)}</div>
        </fieldset>`)}`
        : html`<div class="vazio"><strong>Rodízio desligado</strong>Crie uma regra "Qualquer lead" com a fila de vendedores para distribuir todos os leads que chegarem.</div>`);
    caixa.addEventListener('change', e => {
        if (e.target.matches('[data-campo]')) { ler(); desenhar(); }
    });
    caixa.addEventListener('click', e => {
        const b = e.target.closest('button'); if (!b) return;
        ler();
        if (b.dataset.subir) { const i = Number(b.dataset.subir); [lista[i - 1], lista[i]] = [lista[i], lista[i - 1]]; }
        if (b.dataset.remover) lista.splice(Number(b.dataset.remover), 1);
        desenhar();
    });
    el.querySelector('[data-adicionar]').addEventListener('click', () => { ler(); lista.push({ id: null, campo: '', valor: '', usuarios: [], ativo: true }); desenhar(); });
    aoEnviar(el.querySelector('form'), async () => {
        ler();
        const salvo = await api.put('/api/distribuicao', lista.map(r => ({ id: r.id, campo: r.campo || null, valor: r.valor, usuarios: r.usuarios, ativo: r.ativo })));
        lista = salvo.map(r => ({ ...r, campo: r.campo || '' }));
        desenhar();
        aviso('Rodízio salvo.');
    });
    desenhar();
}
