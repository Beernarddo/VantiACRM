import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';

const formatarCnpj = d => {
    const s = String(d || '').replace(/\D/g, '');
    return s.length === 14 ? s.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : s;
};

export async function tela(el, ctx) {
    const [e, etapas, desc] = await Promise.all([api.get('/api/empresa'), api.get('/api/funil/etapas'), api.get('/api/empresa/descontos')]);
    const pct = v => (v == null ? '' : String(v).replace('.', ','));
    montar(el, html`
        <div class="grade-2" style="align-items:start">
            <div>
            <div class="cartao">
                <h2>Dados da sua empresa</h2>
                <form data-empresa novalidate>
                    <div class="erro-form" role="alert"></div>
                    <div class="campo"><label for="nome">Nome da empresa</label><input id="nome" name="nome" maxlength="160" value="${e.nome}" required></div>
                    <div class="campo"><label for="documento">CNPJ</label><input id="documento" name="documento" inputmode="numeric" maxlength="20" value="${formatarCnpj(e.documento)}" placeholder="00.000.000/0000-00"></div>
                    <button class="botao" type="submit">Salvar</button>
                </form>
            </div>
            <div class="cartao">
                <h2>Limites de desconto</h2>
                <p class="suave pequeno">Desconto máximo por item na proposta sem pedir aprovação. Acima disso, a proposta fica
                    "aguardando aprovação" e o PDF só sai depois que o gestor (até o limite dele) ou o administrador aprovar. Vazio = sem limite.</p>
                <form data-descontos novalidate>
                    <div class="erro-form" role="alert"></div>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="d-vend">Vendedor (%)</label><input id="d-vend" name="vendedor" inputmode="decimal" value="${pct(desc.vendedor)}" placeholder="sem limite"></div>
                        <div class="campo"><label for="d-gest">Gestor (%)</label><input id="d-gest" name="gestor" inputmode="decimal" value="${pct(desc.gestor)}" placeholder="sem limite"></div>
                    </div>
                    <button class="botao" type="submit">Salvar limites</button>
                </form>
            </div>
            </div>
            <div class="cartao">
                <h2>Etapas do funil</h2>
                <p class="suave pequeno">Na ordem em que a venda acontece. A chance (%) é usada na previsão ponderada do painel. "Ganha" e "Perdida" não são etapas: são o resultado.</p>
                <form data-etapas novalidate>
                    <div class="erro-form" role="alert"></div>
                    <div class="etapas-config" data-lista></div>
                    <div style="display:flex;gap:8px;flex-wrap:wrap">
                        <button class="botao secundario" type="button" data-adicionar>+ Etapa</button>
                        <button class="botao" type="submit">Salvar etapas</button>
                    </div>
                </form>
            </div>
        </div>`);

    aoEnviar(el.querySelector('[data-descontos]'), async d => {
        const num = v => { const s = String(v || '').trim().replace('%', '').replace(',', '.'); if (!s) return null; const n = Number(s); if (!Number.isFinite(n)) throw new Error('Use só números (ex.: 10 ou 12,5).'); return n; };
        await api.put('/api/empresa/descontos', { vendedor: num(d.vendedor), gestor: num(d.gestor) });
        aviso('Limites de desconto salvos.');
    });

    aoEnviar(el.querySelector('[data-empresa]'), async d => {
        await api.put('/api/empresa', d);
        aviso('Dados da empresa salvos.');
        await ctx.recarregarEu();
    });

    // Editor de etapas: estado local, salvo de uma vez.
    let lista = etapas.map(x => ({ id: x.id, nome: x.nome, probabilidade: x.probabilidade }));
    const caixa = el.querySelector('[data-lista]');
    const ler = () => {
        caixa.querySelectorAll('.etapa-linha').forEach((linha, i) => {
            lista[i].nome = linha.querySelector('[data-nome]').value;
            lista[i].probabilidade = Number(linha.querySelector('[data-prob]').value || 0);
        });
    };
    const desenhar = () => {
        montar(caixa, html`${lista.map((x, i) => html`
            <div class="etapa-linha">
                <div class="ordem">
                    <button class="botao secundario mini" type="button" data-subir="${i}" ${i === 0 ? 'disabled' : ''} aria-label="Subir ${x.nome}">▲</button>
                    <button class="botao secundario mini" type="button" data-descer="${i}" ${i === lista.length - 1 ? 'disabled' : ''} aria-label="Descer ${x.nome}">▼</button>
                </div>
                <input data-nome maxlength="60" value="${x.nome}" aria-label="Nome da etapa ${i + 1}">
                <div class="prob"><input data-prob type="number" min="0" max="100" value="${x.probabilidade}" aria-label="Chance da etapa ${i + 1} em %"><span class="suave">%</span></div>
                <button class="botao secundario mini" type="button" data-remover="${i}" aria-label="Remover ${x.nome}" ${lista.length === 1 ? 'disabled' : ''}>Remover</button>
            </div>`)}`);
    };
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
        lista.push({ id: null, nome: '', probabilidade: 50 });
        desenhar();
        caixa.querySelector('.etapa-linha:last-child [data-nome]').focus();
    });
    aoEnviar(el.querySelector('[data-etapas]'), async () => {
        ler();
        const salvo = await api.put('/api/funil/etapas', lista);
        lista = salvo.map(x => ({ id: x.id, nome: x.nome, probabilidade: x.probabilidade }));
        desenhar();
        aviso('Etapas salvas.');
    });
    desenhar();
}
