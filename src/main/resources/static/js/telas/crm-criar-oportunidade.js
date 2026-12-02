// CRM > Prospecção > Criar oportunidade: cadastro da oportunidade em página (ao lado do Criar lead).
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';
import {
    campoBusca, ligarBuscas, campoResponsavel, formOrganizacao, camposDe, htmlCampos, lerCampos,
    gradeDe, camposProdutoTipo, camposValores, lerFixos,
} from '../comum.js';

const numOuNull = v => (v === undefined || v === null || v === '' ? null : Number(v));

export async function tela(el, ctx) {
    const [etapas, produtos, resp, defs] = await Promise.all([
        api.get('/api/funil/etapas'),
        api.get('/api/oportunidades/produtos').catch(() => []),
        campoResponsavel(ctx, null),
        camposDe('OPORTUNIDADE'),
    ]);

    montar(el, html`
        <form class="cartao form-pagina" novalidate>
            <h1>Criar oportunidade</h1>
            <p class="suave">Negócio em andamento com um cliente. Ela entra no Pipeline, na etapa escolhida.</p>
            <div class="erro-form" role="alert"></div>

            <h3 class="secao-form">Cliente</h3>
            <div class="grade-2 compacta">
                <div>
                    ${campoBusca({ nome: 'organizacaoId', tipo: 'organizacoes', rotulo: 'Empresa (cliente)' })}
                    <p class="pequeno" style="margin-top:-8px">Não está cadastrada? <button class="link" type="button" data-cadastrar>Cadastrar cliente</button></p>
                </div>
                ${campoBusca({ nome: 'contatoId', tipo: 'contatos', rotulo: 'Contato', dica: 'Sem empresa escolhida, usa a do contato.' })}
            </div>

            <h3 class="secao-form">Negócio</h3>
            <div class="campo"><label for="co-titulo">Título *</label>
                <input id="co-titulo" name="titulo" maxlength="160" required placeholder="Ex.: Link 500MB - Padaria Central"></div>
            ${gradeDe([...camposProdutoTipo('co', { produtos }), html`
                <div class="campo"><label for="co-etapa">Etapa</label>
                    <select id="co-etapa" name="etapaId">${etapas.map(e => html`<option value="${e.id}">${e.nome}</option>`)}</select></div>`])}
            ${camposValores('co')}
            <div class="grade-3 compacta">
                <div class="campo"><label for="co-prev">Previsão de fechamento</label><input id="co-prev" name="previsaoFechamento" type="date"></div>
                <div class="campo"><label for="co-origem">Origem</label><input id="co-origem" name="origem" maxlength="60" list="co-origens">
                    <datalist id="co-origens"><option>Prospecção ativa</option><option>Indicação</option><option>Site</option><option>Cliente antigo</option><option>Evento</option></datalist></div>
                <div>${resp}</div>
            </div>

            ${defs.length ? html`<h3 class="secao-form">Informações adicionais</h3>${htmlCampos(defs)}` : ''}

            <div class="botoes" style="justify-content:flex-start">
                <button class="botao" type="submit" data-depois="ficha">Salvar oportunidade</button>
                <button class="botao secundario" type="submit" data-depois="outra">Salvar e criar outra</button>
            </div>
        </form>`);

    ligarBuscas(el);
    const form = el.querySelector('form');
    let depois = 'ficha';
    form.querySelectorAll('[data-depois]').forEach(b => b.addEventListener('click', () => { depois = b.dataset.depois; }));
    el.querySelector('[data-cadastrar]').addEventListener('click', async () => {
        const org = await formOrganizacao(ctx);
        if (!org) return;
        const caixa = el.querySelector('[data-busca="organizacoes"]');
        caixa.querySelector('input[type=hidden]').value = org.id;
        caixa.querySelector('input[type=text]').value = org.nome;
    });

    aoEnviar(form, async d => {
        const op = await api.post('/api/oportunidades', {
            titulo: d.titulo, etapaId: numOuNull(d.etapaId), organizacaoId: numOuNull(d.organizacaoId), contatoId: numOuNull(d.contatoId),
            responsavelId: numOuNull(d.responsavelId), origem: d.origem,
            previsaoFechamento: d.previsaoFechamento || null, ...lerFixos(d),
            extras: lerCampos(form, defs),
        });
        aviso('Oportunidade criada.');
        if (depois === 'outra') ctx.ir('crm/criar-oportunidade');
        else ctx.ir('oportunidade/' + op.id);
    });
}
