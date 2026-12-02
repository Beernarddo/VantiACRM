// Agenda (como a do Nexo): calendário do mês com os compromissos e os feriados nacionais.
// Células maiores que as do Nexo. A visão em Lista (atrasadas, hoje, próximas...) continua em atividades.js.
import { api } from '../api.js';
import { html, montar, modal } from '../ui.js';
import { formAtividade, itemAtividade, ligarAtividades, gerencia, equipe, TIPO_ATIVIDADE } from '../comum.js';

const LISTA = ['atrasadas', 'hoje', 'proximas', 'sem-prazo', 'concluidas'];
const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];
const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
const MAX_NO_DIA = 4;
const estado = { ano: null, mes: null, resp: null };

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const hora = s => (s && s.length >= 16 ? s.slice(11, 16) : '');

/** Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher). */
function pascoa(ano) {
    const a = ano % 19, b = Math.floor(ano / 100), c = ano % 100, d = Math.floor(b / 4), e = b % 4;
    const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const mes = Math.floor((h + l - 7 * m + 114) / 31), dia = ((h + l - 7 * m + 114) % 31) + 1;
    return new Date(ano, mes - 1, dia);
}

/** Feriados nacionais (e os facultativos mais comuns) do ano: { "2026-12-25": {nome, tipo} }. */
function feriados(ano) {
    const f = {};
    const fixo = (m, d, nome) => { f[`${ano}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`] = { nome, tipo: 'NACIONAL' }; };
    fixo(1, 1, 'Confraternização Universal'); fixo(4, 21, 'Tiradentes'); fixo(5, 1, 'Dia do Trabalho');
    fixo(9, 7, 'Independência'); fixo(10, 12, 'N. Sra. Aparecida'); fixo(11, 2, 'Finados');
    fixo(11, 15, 'Proclamação da República'); fixo(11, 20, 'Consciência Negra'); fixo(12, 25, 'Natal');
    const p = pascoa(ano);
    const rel = (dias, nome, tipo) => { const d = new Date(p); d.setDate(d.getDate() + dias); f[iso(d)] = { nome, tipo }; };
    rel(-48, 'Carnaval', 'FACULTATIVO'); rel(-47, 'Carnaval', 'FACULTATIVO');
    rel(-2, 'Sexta-feira Santa', 'NACIONAL'); rel(60, 'Corpus Christi', 'FACULTATIVO');
    return f;
}

export async function tela(el, ctx) {
    if (LISTA.includes(ctx.params[0])) {
        const lista = await import('./atividades.js?v=9');
        return lista.tela(el, ctx);
    }
    const hoje = new Date();
    if (estado.ano == null) { estado.ano = hoje.getFullYear(); estado.mes = hoje.getMonth(); }
    const primeiro = new Date(estado.ano, estado.mes, 1);
    const inicioGrade = new Date(primeiro); inicioGrade.setDate(1 - primeiro.getDay());
    const fimGrade = new Date(inicioGrade); fimGrade.setDate(inicioGrade.getDate() + 41);
    const resp = estado.resp ? '&responsavelId=' + estado.resp : '';

    const [itens, atrasadas, time] = await Promise.all([
        api.get(`/api/atividades/calendario?de=${iso(inicioGrade)}&ate=${iso(fimGrade)}${resp}`),
        api.get('/api/atividades?filtro=atrasadas' + resp),
        gerencia(ctx) ? equipe() : Promise.resolve([]),
    ]);
    const fer = { ...feriados(estado.ano - (estado.mes === 0 ? 1 : 0)), ...feriados(estado.ano), ...feriados(estado.ano + (estado.mes === 11 ? 1 : 0)) };
    const porDia = {};
    for (const a of itens) {
        const quando = a.prazo || a.concluidaEm;
        if (!quando) continue;
        (porDia[quando.slice(0, 10)] ||= []).push(a);
    }
    const hojeIso = iso(hoje);
    const fimSemana = new Date(hoje); fimSemana.setDate(hoje.getDate() + (6 - hoje.getDay()));
    const pendentes = itens.filter(a => !a.concluida && a.prazo);
    const deHoje = pendentes.filter(a => a.prazo.slice(0, 10) === hojeIso).length;
    const daSemana = pendentes.filter(a => a.prazo.slice(0, 10) >= hojeIso && a.prazo.slice(0, 10) <= iso(fimSemana)).length;
    const feriadosMes = Object.keys(fer).filter(k => k.startsWith(`${estado.ano}-${String(estado.mes + 1).padStart(2, '0')}`)).length;

    const dias = [];
    for (let i = 0; i < 42; i++) { const d = new Date(inicioGrade); d.setDate(inicioGrade.getDate() + i); dias.push(d); }

    montar(el, html`
        <div class="cabecalho" style="margin-bottom:16px">
            <div><h1>Agenda</h1><p class="suave">Compromissos, tarefas e ligações da ${gerencia(ctx) ? 'equipe' : 'sua carteira'}, com os feriados nacionais.</p></div>
            <div class="acoes-ficha">
                <div class="periodo" role="group" aria-label="Visão">
                    <button type="button" aria-pressed="true">Calendário</button>
                    <button type="button" data-lista>Lista</button>
                </div>
                <button class="botao" type="button" data-novo>Novo compromisso</button>
            </div>
        </div>

        <div class="indicadores">
            <a class="indicador-link" href="#/agenda/atrasadas"><div class="cartao indicador"><div class="rotulo-ind">Atrasadas</div>
                <div class="valor ${atrasadas.total ? 'atrasada' : ''}">${atrasadas.total}</div><div class="detalhe">ver lista</div></div></a>
            <a class="indicador-link" href="#/agenda/hoje"><div class="cartao indicador"><div class="rotulo-ind">Para hoje</div><div class="valor">${deHoje}</div><div class="detalhe">pendentes</div></div></a>
            <div class="cartao indicador"><div class="rotulo-ind">Até o fim da semana</div><div class="valor">${daSemana}</div><div class="detalhe">pendentes</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Feriados no mês</div><div class="valor">${feriadosMes}</div><div class="detalhe">nacionais e facultativos</div></div>
        </div>

        <section class="cartao calendario">
            <div class="cal-topo">
                <button class="botao secundario" type="button" data-mes="-1">Anterior</button>
                <div class="cal-titulo">
                    <h2>${MESES[estado.mes]} de ${estado.ano}</h2>
                    ${estado.ano !== hoje.getFullYear() || estado.mes !== hoje.getMonth() ? html`<button class="link pequeno" type="button" data-hoje>voltar para hoje</button>` : ''}
                </div>
                <div class="acoes-ficha">
                    ${gerencia(ctx) ? html`<select data-resp aria-label="Responsável" style="width:auto">
                        <option value="">Toda a equipe</option>
                        ${time.map(u => html`<option value="${u.id}" ${String(u.id) === String(estado.resp ?? '') ? 'selected' : ''}>${u.nome}</option>`)}
                    </select>` : ''}
                    <button class="botao secundario" type="button" data-mes="1">Próximo</button>
                </div>
            </div>
            <div class="cal-grade" role="grid" aria-label="${MESES[estado.mes]} de ${estado.ano}">
                ${DIAS.map(d => html`<div class="cal-cab" role="columnheader">${d}</div>`)}
                ${dias.map(d => {
                    const k = iso(d);
                    const lista = porDia[k] || [];
                    const f = fer[k];
                    const fora = d.getMonth() !== estado.mes;
                    return html`
                        <div class="cal-dia ${fora ? 'fora' : ''} ${k === hojeIso ? 'hoje' : ''} ${f ? 'feriado' : ''} ${d.getDay() === 0 || d.getDay() === 6 ? 'fds' : ''}"
                             role="gridcell" data-dia="${k}" tabindex="-1">
                            <div class="cal-num"><span>${d.getDate()}</span>${lista.length ? html`<span class="cal-qtd">${lista.length}</span>` : ''}</div>
                            ${f ? html`<div class="cal-feriado">${f.nome} <span class="selo-mini">${f.tipo}</span></div>` : ''}
                            ${lista.slice(0, MAX_NO_DIA).map(a => html`
                                <button type="button" class="cal-item tipo-${a.tipo.toLowerCase()} ${a.concluida ? 'feito' : ''} ${a.atrasada ? 'atrasado' : ''}"
                                        data-item="${a.id}" title="${TIPO_ATIVIDADE[a.tipo]}: ${a.titulo} · ${a.responsavel.nome}">
                                    ${hora(a.prazo) && hora(a.prazo) !== '00:00' ? html`<b>${hora(a.prazo)}</b> ` : ''}${a.titulo}
                                </button>`)}
                            ${lista.length > MAX_NO_DIA ? html`<button type="button" class="link pequeno cal-mais" data-mais="${k}">+${lista.length - MAX_NO_DIA} mais</button>` : ''}
                        </div>`;
                })}
            </div>
            <div class="cal-legenda pequeno suave">
                ${['TAREFA', 'REUNIAO', 'LIGACAO', 'EMAIL', 'WHATSAPP', 'NOTA'].map(t => html`<span><i class="cal-cor tipo-${t.toLowerCase()}"></i>${TIPO_ATIVIDADE[t]}</span>`)}
                <span>Clique num dia para marcar um compromisso.</span>
            </div>
        </section>`);

    const recarregar = () => tela(el, ctx);
    const celular = () => matchMedia('(max-width: 860px)').matches;
    el.querySelector('[data-lista]').addEventListener('click', () => ctx.ir('agenda/hoje'));
    el.querySelector('[data-novo]').addEventListener('click', async () => { if (await formAtividade(ctx, { tipoInicial: 'REUNIAO' })) recarregar(); });
    el.querySelectorAll('[data-mes]').forEach(b => b.addEventListener('click', () => {
        const d = new Date(estado.ano, estado.mes + Number(b.dataset.mes), 1);
        estado.ano = d.getFullYear(); estado.mes = d.getMonth();
        recarregar();
    }));
    el.querySelector('[data-hoje]')?.addEventListener('click', () => { estado.ano = hoje.getFullYear(); estado.mes = hoje.getMonth(); recarregar(); });
    el.querySelector('[data-resp]')?.addEventListener('change', e => { estado.resp = e.target.value || null; recarregar(); });

    const abrirDia = k => {
        const lista = porDia[k] || [];
        const [a, m, d] = k.split('-');
        const { el: m2, fechar } = modal(html`
            <h2>${d}/${m}/${a}</h2>
            ${fer[k] ? html`<p class="suave">${fer[k].nome} · feriado ${fer[k].tipo.toLowerCase()}</p>` : ''}
            ${lista.length ? html`<ul class="atividades">${lista.map(x => itemAtividade(x, { mostrarVinculo: true }))}</ul>` : html`<p class="suave">Nada marcado neste dia.</p>`}
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Fechar</button>
                <button class="botao" type="button" data-marcar>Marcar compromisso</button>
            </div>`);
        ligarAtividades(m2, ctx, lista, () => { fechar(); recarregar(); });
        m2.querySelector('[data-marcar]').addEventListener('click', async () => {
            fechar();
            if (await formAtividade(ctx, { tipoInicial: 'REUNIAO', prazoInicial: k + 'T09:00' })) recarregar();
        });
    };
    el.querySelectorAll('[data-item]').forEach(b => b.addEventListener('click', async e => {
        e.stopPropagation();
        const a = itens.find(x => String(x.id) === b.dataset.item);
        if (await formAtividade(ctx, { atividade: a })) recarregar();
    }));
    el.querySelectorAll('[data-mais]').forEach(b => b.addEventListener('click', e => { e.stopPropagation(); abrirDia(b.dataset.mais); }));
    el.querySelectorAll('.cal-dia').forEach(c => c.addEventListener('click', async () => {
        // No celular o dia é pequeno: abre a lista do dia. No computador: marca um compromisso no dia.
        if (celular() || (porDia[c.dataset.dia] || []).length > MAX_NO_DIA) return abrirDia(c.dataset.dia);
        if (await formAtividade(ctx, { tipoInicial: 'REUNIAO', prazoInicial: c.dataset.dia + 'T09:00' })) recarregar();
    }));
}
