// Configurações > Playbook do funil (admin e gestor): para cada etapa, o objetivo/roteiro que o
// vendedor vê na oportunidade, os campos exigidos para entrar nela e quando a negociação "esfria".
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';

export async function tela(el, ctx) {
    const [etapas, campos] = await Promise.all([api.get('/api/funil/etapas'), api.get('/api/funil/etapas/campos')]);
    montar(el, html`
        <p class="suave" style="margin-top:0">O playbook aparece na oportunidade, na etapa em que ela está. Os campos obrigatórios
            são cobrados quando alguém tenta <strong>avançar</strong> para a etapa (voltar não cobra). A negociação aparece como
            <span class="selo frio">Esfriando</span> no funil depois de X dias sem atividade.
            ${ctx.eu.usuario.papel === 'ADMIN' ? html`Para criar, renomear ou reordenar etapas, use a aba Conta e funil.` : ''}</p>
        <div class="grade-regras">
            ${etapas.map((e, i) => html`
                <form class="cartao" data-etapa="${e.id}" novalidate>
                    <h3 style="margin-top:0">${i + 1}. ${e.nome} <span class="suave pequeno">· chance ${e.probabilidade}%</span></h3>
                    <div class="erro-form" role="alert"></div>
                    <div class="campo"><label for="pb-${e.id}">Playbook (objetivo e roteiro da etapa)</label>
                        <textarea id="pb-${e.id}" name="playbook" rows="4" maxlength="2000" placeholder="Ex.: Objetivo: confirmar a necessidade e quem decide.&#10;1. Ligar e entender o cenário atual&#10;2. Perguntar orçamento e prazo&#10;3. Agendar a apresentação">${e.playbook || ''}</textarea></div>
                    <fieldset class="campo">
                        <legend>Obrigatório para entrar nesta etapa</legend>
                        <div class="caixas">${campos.map(c => html`
                            <label class="tipo"><input type="checkbox" name="campo" value="${c.chave}" ${(e.camposObrigatorios || []).includes(c.chave) ? 'checked' : ''}><span>${c.nome}</span></label>`)}</div>
                    </fieldset>
                    <div class="campo"><label for="esf-${e.id}">Esfria depois de (dias sem atividade)</label>
                        <input id="esf-${e.id}" name="diasEsfriar" type="number" min="1" max="365" value="${e.diasEsfriar ?? ''}" placeholder="Não avisar" style="max-width:160px"></div>
                    <button class="botao" type="submit">Salvar ${e.nome}</button>
                </form>`)}
        </div>`);

    el.querySelectorAll('form[data-etapa]').forEach(form => aoEnviar(form, async d => {
        const marcados = [...form.querySelectorAll('input[name=campo]:checked')].map(x => x.value);
        await api.put(`/api/funil/etapas/${form.dataset.etapa}/regras`, {
            playbook: d.playbook, camposObrigatorios: marcados, diasEsfriar: d.diasEsfriar === '' ? null : Number(d.diasEsfriar),
        });
        aviso('Regras da etapa salvas.');
    }));
}
