// Configurações › Personalização (admin): o CRM se ajusta ao tipo de negócio do cliente.
// Modelo de partida (segmento) + ajuste fino: módulos do menu, campos da oportunidade e opções do Tipo.
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';
import { confirmar } from '../comum.js';

export async function tela(el, ctx) {
    const [p, op] = await Promise.all([api.get('/api/empresa/personalizacao'), api.get('/api/empresa/personalizacao/opcoes')]);
    const atual = ctx.eu.empresa.segmento || 'ASSINATURA';

    montar(el, html`
        <div class="cartao" style="max-width:920px">
            <h2>Modelo do seu negócio</h2>
            <p class="suave pequeno">Ponto de partida pronto para o tipo de venda: menu, campos da oportunidade e opções do "Tipo".
                Depois de aplicar, ajuste o que quiser logo abaixo.</p>
            <form data-modelo novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="modelos">${op.segmentos.map(s => html`
                    <label class="modelo">
                        <input type="radio" name="segmento" value="${s.codigo}" ${s.codigo === atual ? 'checked' : ''}>
                        <span>
                            <strong>${s.nome}${s.codigo === atual ? html` <span class="selo verde">atual</span>` : ''}</strong>
                            <span class="suave pequeno">${s.descricao}</span>
                            <span class="pequeno">Funil: ${s.etapas.join(' › ')}</span>
                        </span>
                    </label>`)}
                </div>
                <label class="linha-check"><input type="checkbox" name="trocarFunil" value="true">
                    Trocar também as etapas do funil e os motivos de perda (só enquanto a conta não tem oportunidades)</label>
                <button class="botao" type="submit">Aplicar modelo</button>
            </form>
        </div>

        <form data-ajuste class="cartao" style="max-width:920px" novalidate>
            <h2>Ajuste fino</h2>
            <div class="erro-form" role="alert"></div>
            <h3 class="secao-form">Menu</h3>
            <p class="suave pequeno">Desligue o que a empresa não usa. Os dados não são apagados: ligando de novo, tudo volta.</p>
            <div class="caixas">${Object.entries(op.modulos).map(([k, nome]) => html`
                <label class="tipo"><input type="checkbox" data-modulo="${k}" ${p.modulosDesligados.includes(k) ? '' : 'checked'}><span>${nome}</span></label>`)}
            </div>

            <h3 class="secao-form">Campos da oportunidade</h3>
            <p class="suave pequeno">Esconda o que não faz sentido e troque o nome do que fica (ex.: "Instalação" vira "Frete").
                O valor sempre aparece, porque é ele que soma no funil, nas metas e na previsão.</p>
            <div class="campos-perso">${Object.entries(op.campos).map(([k, original]) => html`
                <div class="linha-perso">
                    <label class="linha-check"><input type="checkbox" data-visivel="${k}" ${p.campos[k].visivel ? 'checked' : ''} ${k === 'valor' ? 'disabled' : ''}> ${original}</label>
                    <input data-rotulo="${k}" maxlength="40" value="${p.campos[k].rotulo}" aria-label="Nome do campo ${original}" placeholder="${original}">
                </div>`)}
            </div>

            <div class="campo"><label for="pz-tipos">Opções do campo "${p.campos.tipo.rotulo}"</label>
                <textarea id="pz-tipos" name="tipos" rows="5">${p.tipos.join('\n')}</textarea>
                <div class="dica">Uma por linha (até 20).</div></div>
            <button class="botao" type="submit">Salvar ajustes</button>
        </form>`);

    aoEnviar(el.querySelector('[data-modelo]'), async d => {
        const s = op.segmentos.find(x => x.codigo === d.segmento);
        if (!s) throw new Error('Escolha um modelo.');
        const trocar = d.trocarFunil === 'true';
        const ok = await confirmar('Aplicar o modelo "' + s.nome + '"?',
            'Menu, campos e opções do Tipo voltam ao padrão desse modelo (os ajustes de hoje são substituídos).'
            + (trocar ? ' As etapas do funil viram: ' + s.etapas.join(', ') + '.' : ''), 'Aplicar');
        if (!ok) return;
        await api.post('/api/empresa/segmento', { segmento: s.codigo, trocarFunil: trocar });
        aviso('Modelo aplicado.');
        await ctx.recarregarEu();
    });

    aoEnviar(el.querySelector('[data-ajuste]'), async d => {
        const f = el.querySelector('[data-ajuste]');
        const campos = {};
        Object.keys(op.campos).forEach(k => {
            campos[k] = { visivel: f.querySelector(`[data-visivel="${k}"]`).checked, rotulo: f.querySelector(`[data-rotulo="${k}"]`).value };
        });
        await api.put('/api/empresa/personalizacao', {
            modulosDesligados: [...f.querySelectorAll('[data-modulo]')].filter(c => !c.checked).map(c => c.dataset.modulo),
            campos,
            tipos: String(d.tipos || '').split('\n').map(t => t.trim()).filter(Boolean),
        });
        aviso('Personalização salva.');
        await ctx.recarregarEu();
    });
}
