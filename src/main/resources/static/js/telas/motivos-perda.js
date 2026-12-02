// Configurações > Motivos de perda (admin e gestor): a lista que aparece no "Perdeu" e agrupa o relatório.
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';

export async function tela(el) {
    let lista = (await api.get('/api/motivos-perda?inativos=true')).filter(m => m.ativo);
    montar(el, html`
        <div class="cartao" style="max-width:640px">
            <h2>Motivos de perda</h2>
            <p class="suave pequeno">Quem marca uma oportunidade como perdida escolhe um destes motivos (e pode escrever um detalhe).
                Assim o relatório mostra, sem variação de escrita, por que a empresa está perdendo. Remover um motivo não apaga o que já foi registrado.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="etapas-config" data-lista></div>
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                    <button class="botao secundario" type="button" data-adicionar>+ Motivo</button>
                    <button class="botao" type="submit">Salvar motivos</button>
                </div>
            </form>
        </div>`);
    const caixa = el.querySelector('[data-lista]');
    const ler = () => caixa.querySelectorAll('.etapa-linha').forEach((l, i) => { lista[i].nome = l.querySelector('[data-nome]').value; });
    const desenhar = () => montar(caixa, html`${lista.map((m, i) => html`
        <div class="etapa-linha">
            <div class="ordem">
                <button class="botao secundario mini" type="button" data-subir="${i}" ${i === 0 ? 'disabled' : ''} aria-label="Subir ${m.nome}">▲</button>
                <button class="botao secundario mini" type="button" data-descer="${i}" ${i === lista.length - 1 ? 'disabled' : ''} aria-label="Descer ${m.nome}">▼</button>
            </div>
            <input data-nome maxlength="80" value="${m.nome}" aria-label="Motivo ${i + 1}">
            <button class="botao secundario mini" type="button" data-remover="${i}" aria-label="Remover ${m.nome}">Remover</button>
        </div>`)}`);
    caixa.addEventListener('click', ev => {
        const b = ev.target.closest('button'); if (!b) return;
        ler();
        const troca = (i, j) => { [lista[i], lista[j]] = [lista[j], lista[i]]; };
        if (b.dataset.subir) troca(Number(b.dataset.subir), Number(b.dataset.subir) - 1);
        if (b.dataset.descer) troca(Number(b.dataset.descer), Number(b.dataset.descer) + 1);
        if (b.dataset.remover) lista.splice(Number(b.dataset.remover), 1);
        desenhar();
    });
    el.querySelector('[data-adicionar]').addEventListener('click', () => {
        ler();
        lista.push({ id: null, nome: '' });
        desenhar();
        caixa.querySelector('.etapa-linha:last-child [data-nome]').focus();
    });
    aoEnviar(el.querySelector('form'), async () => {
        ler();
        const salvo = await api.put('/api/motivos-perda', lista.map(m => ({ id: m.id, nome: m.nome, ativo: true })));
        lista = salvo.filter(m => m.ativo);
        desenhar();
        aviso('Motivos salvos.');
    });
    desenhar();
}
