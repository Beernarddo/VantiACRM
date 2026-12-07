// Visão Geral (como a do Nexo): abas Atividades e Oportunidades, período e responsável.
import { api } from '../api.js';
import { html, montar, aviso } from '../ui.js';
import { moduloLigado, temModulo } from '../perfil.js';
import {
    reais, reaisCurto, data, barras, itemAtividade, ligarAtividades, gerencia, equipe, TIPO_ATIVIDADE,
} from '../comum.js';

const PERIODOS = { tudo: 'Tudo', hoje: 'Hoje', mes: 'Mês vigente', personalizado: 'Personalizado' };
const estado = { periodo: 'mes', de: null, ate: null, resp: null };
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

function intervalo() {
    const hoje = new Date();
    if (estado.periodo === 'hoje') return [iso(hoje), iso(hoje)];
    if (estado.periodo === 'mes') return [iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)), iso(hoje)];
    if (estado.periodo === 'personalizado') return [estado.de, estado.ate];
    return [null, null];
}

const ABAS = { prioridades: 'Prioridades do dia', oportunidades: 'Oportunidades', leads: 'Leads', atividades: 'Atividades', metas: 'Metas', previsao: 'Previsão' };
// Leads some quando a empresa desligou a prospecção (Configurações › Personalização).
const PLANO_DA_ABA = { metas: 'metas', previsao: 'previsao' };
const abasVisiveis = () => Object.fromEntries(Object.entries(ABAS).filter(([k]) => (k !== 'leads' || moduloLigado('leads'))
    && (!PLANO_DA_ABA[k] || temModulo(PLANO_DA_ABA[k]))));
const abasHtml = aba => html`
    <div class="abas-pilula" role="tablist">
        ${Object.entries(abasVisiveis()).map(([k, nome]) => html`
            <button role="tab" type="button" data-aba="${k}" aria-selected="${k === aba}">${nome}</button>`)}
    </div>`;

export async function tela(el, ctx) {
    const aba = abasVisiveis()[ctx.params[0]] ? ctx.params[0] : 'oportunidades';
    if (aba === 'metas') return metas(el, ctx);
    if (aba === 'prioridades' || aba === 'previsao') {
        const m = await import(aba === 'prioridades' ? './prioridades.js?v=1' : './previsao.js?v=1');
        return m.tela(el, ctx, abasHtml(aba));
    }
    if (aba !== 'atividades') return tabela(el, ctx, aba);
    const [de, ate] = intervalo();
    const qs = new URLSearchParams();
    if (de) qs.set('de', de);
    if (ate) qs.set('ate', ate);
    if (estado.resp) qs.set('responsavelId', estado.resp);
    const resp = estado.resp ? `&responsavelId=${estado.resp}` : '';

    const [v, lista, time] = await Promise.all([
        api.get('/api/visao-geral?' + qs),
        Promise.all([api.get('/api/atividades?filtro=atrasadas' + resp), api.get('/api/atividades?filtro=hoje' + resp)]),
        gerencia(ctx) ? equipe() : Promise.resolve([]),
    ]);
    const A = v.atividades, O = v.oportunidades;
    const textoPeriodo = estado.periodo === 'tudo' ? 'todo o período'
        : de === ate ? data(de) : `${data(de)} a ${data(ate)}`;

    montar(el, html`
        <div class="cabecalho">
            <div>
                <h1>Visão Geral</h1>
                <p class="suave"><strong>${O.abertas}</strong> oportunidade(s) aberta(s) · <strong>${A.atrasadas + A.hoje}</strong> atividade(s) para hoje ou atrasada(s)</p>
            </div>
            <div class="periodo" role="group" aria-label="Período">
                ${Object.entries(PERIODOS).map(([k, nome]) => html`
                    <button type="button" data-periodo="${k}" aria-pressed="${k === estado.periodo}">${nome}</button>`)}
            </div>
        </div>

        ${abasHtml(aba)}

        ${gerencia(ctx) || estado.periodo === 'personalizado' ? html`
            <div class="cartao filtros">
                ${gerencia(ctx) ? html`
                    <div class="campo"><label for="vg-resp">Responsável</label>
                        <select id="vg-resp" data-resp>
                            <option value="">Toda a equipe</option>
                            ${time.map(u => html`<option value="${u.id}" ${String(u.id) === String(estado.resp ?? '') ? 'selected' : ''}>${u.nome}</option>`)}
                        </select></div>` : ''}
                ${estado.periodo === 'personalizado' ? html`
                    <div class="campo"><label for="vg-de">De</label><input id="vg-de" type="date" value="${estado.de || ''}"></div>
                    <div class="campo"><label for="vg-ate">Até</label><input id="vg-ate" type="date" value="${estado.ate || ''}"></div>
                    <div class="campo"><span class="rotulo">&nbsp;</span><button class="botao secundario" type="button" data-aplicar>Aplicar</button></div>` : ''}
            </div>` : ''}

        ${abaAtividades(A, lista, textoPeriodo, ctx)}`);

    const recarregar = () => tela(el, ctx);
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('visao-geral/' + b.dataset.aba)));
    el.querySelectorAll('[data-periodo]').forEach(b => b.addEventListener('click', () => {
        estado.periodo = b.dataset.periodo;
        if (estado.periodo === 'personalizado' && !estado.de) {
            const hoje = new Date();
            estado.de = iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)); estado.ate = iso(hoje);
        }
        recarregar();
    }));
    el.querySelector('[data-resp]')?.addEventListener('change', e => { estado.resp = e.target.value || null; recarregar(); });
    el.querySelector('[data-aplicar]')?.addEventListener('click', () => {
        const d = el.querySelector('#vg-de').value, a = el.querySelector('#vg-ate').value;
        if (!d || !a) return aviso('Escolha as duas datas.', 'erro');
        estado.de = d; estado.ate = a;
        recarregar().catch(e => aviso(e.message, 'erro'));
    });
    if (aba === 'atividades') ligarAtividades(el, ctx, [...lista[0].itens, ...lista[1].itens], recarregar);
}

function abaAtividades(A, [atrasadas, hoje], textoPeriodo, ctx) {
    const pendentes = [...atrasadas.itens, ...hoje.itens].slice(0, 12);
    const porTipo = A.concluidasPorTipo.filter(t => t.quantidade > 0);
    return html`
        <div class="indicadores">
            <a class="indicador-link" href="#/agenda/atrasadas"><div class="cartao indicador destaque-alerta">
                <div class="rotulo-ind">Atrasadas</div><div class="valor">${A.atrasadas}</div>
                <div class="detalhe ${A.atrasadas ? 'alerta' : ''}">${A.atrasadas ? 'precisam de atenção' : 'nada atrasado'}</div></div></a>
            <a class="indicador-link" href="#/agenda/hoje"><div class="cartao indicador">
                <div class="rotulo-ind">Para hoje</div><div class="valor">${A.hoje}</div><div class="detalhe">ainda pendentes</div></div></a>
            <a class="indicador-link" href="#/agenda/proximas"><div class="cartao indicador">
                <div class="rotulo-ind">Próximos 7 dias</div><div class="valor">${A.proximos7Dias}</div><div class="detalhe">agendadas</div></div></a>
            <div class="cartao indicador">
                <div class="rotulo-ind">Concluídas</div><div class="valor">${A.concluidas}</div>
                <div class="detalhe">${A.ligacoes} ligação(ões) · ${A.ligacoesAtendidas} atendida(s) · ${textoPeriodo}</div></div>
        </div>
        <div class="grade-2" style="align-items:start">
            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Atrasadas e de hoje</h2><a class="pequeno" href="#/agenda">Abrir agenda</a></div>
                ${pendentes.length ? html`<ul class="atividades">${pendentes.map(a => itemAtividade(a, { mostrarVinculo: true }))}</ul>`
                    : html`<p class="suave">Nada pendente para hoje.</p>`}
            </section>
            <div>
                <section class="cartao">
                    <h2>Concluídas por tipo</h2>
                    <p class="suave pequeno">${textoPeriodo}</p>
                    ${barras(porTipo.map(t => ({ rotulo: TIPO_ATIVIDADE[t.chave], valor: t.quantidade, texto: String(t.quantidade) })))}
                </section>
                ${gerencia(ctx) ? html`
                    <section class="cartao">
                        <h2>Concluídas por responsável</h2>
                        <p class="suave pequeno">${textoPeriodo}</p>
                        ${barras(A.concluidasPorResponsavel.map(p => ({ rotulo: p.responsavel.nome, valor: p.quantidade, texto: String(p.quantidade) })))}
                    </section>` : ''}
            </div>
        </div>`;
}

/**
 * Abas Oportunidades e Leads: as tabelas com filtros e totais (como a Visão Geral do Nexo).
 * Em Oportunidades, abaixo da tabela, o funil por etapa e por responsável.
 */
async function tabela(el, ctx, aba) {
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <div>
                <h1>Visão Geral</h1>
                <p class="suave">${aba === 'leads' ? 'Leads da base, com os totais. Filtre por status, responsável, interesse e período.'
                    : 'Oportunidades da base, com os totais. Filtre por status, etapa, responsável, produto e período.'}</p>
            </div>
        </div>
        ${abasHtml(aba)}
        <div data-tabela></div>
        <div data-graficos></div>`);
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('visao-geral/' + b.dataset.aba)));
    const mod = await import((aba === 'leads' ? './crm-leads.js' : './crm-oportunidades.js') + '?v=9');
    await mod.tela(el.querySelector('[data-tabela]'), ctx);
    if (aba === 'oportunidades') graficos(el.querySelector('[data-graficos]')).catch(() => {});
}

async function graficos(caixa) {
    const O = (await api.get('/api/visao-geral')).oportunidades;
    montar(caixa, html`
        <div class="grade-2" style="align-items:start">
            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Oportunidades / Etapa</h2><a class="pequeno" href="#/pipeline">Abrir pipeline</a></div>
                <p class="suave pequeno">Abertas agora, em quantidade.</p>
                ${barras(O.porEtapa.map(e => ({
                    rotulo: e.etapa.nome, valor: e.quantidade, texto: `${e.quantidade} · ${reaisCurto(e.valor)}`, href: '#/pipeline',
                    dica: `${e.etapa.nome}: ${e.quantidade} oportunidade(s), ${reais(e.valor)}, chance ${e.probabilidade}%`,
                })), { vazio: 'Nenhuma oportunidade aberta.' })}
            </section>
            <section class="cartao">
                <h2>Abertas por responsável</h2>
                <p class="suave pequeno">Valor no funil de cada pessoa.</p>
                ${barras(O.abertasPorResponsavel.map(p => ({
                    rotulo: p.responsavel.nome, valor: Number(p.valor), texto: `${reaisCurto(p.valor)} · ${p.quantidade}`,
                })), { vazio: 'Nenhuma oportunidade aberta.' })}
            </section>
        </div>`);
}

async function metas(el, ctx) {
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px"><div><h1>Visão Geral</h1>
            <p class="suave">Metas do mês por pessoa e o ranking de vendas.</p></div></div>
        ${abasHtml('metas')}
        <div data-metas></div>`);
    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('visao-geral/' + b.dataset.aba)));
    const mod = await import('./metas.js?v=1');
    await mod.tela(el.querySelector('[data-metas]'), ctx);
}
