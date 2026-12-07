<!-- Relatórios (#/relatorios): vendas num período — indicadores, gráficos (opcionais), tabela ordenável agrupada
     por vendedor, origem, produto ou tipo, e motivos de perda. O que a pessoa escolhe (agrupar, ordem, gráficos)
     fica guardado no navegador. #/relatorios/inspecao desenha partes/Inspecao.vue. (de telas/relatorios.js) -->
<script setup>
import { computed, defineAsyncComponent, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { reais, reaisCurto, data } from '@/util/formato.js';
import Barras from '@/componentes/Barras.vue';
import AbasRelatorio from './partes/AbasRelatorio.vue';
import ThOrdenar from './partes/ThOrdenar.vue';
import GraficoEvolucao from './partes/GraficoEvolucao.vue';
import { estado, pref, guardar, PADRAO, SERIES, TRECHO, rotuloTrecho } from './partes/relatorios-comum.js';

const Inspecao = defineAsyncComponent(() => import('./partes/Inspecao.vue'));
const RelatorioFaturamento = defineAsyncComponent(() => import('./partes/RelatorioFaturamento.vue'));

const props = defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();
const inspecao = props.params[0] === 'inspecao' && sessao.temModulo('previsao');
/** #/relatorios/faturamento: sub-tela própria (partes/RelatorioFaturamento.vue), como a inspeção. */
const faturamento = props.params[0] === 'faturamento';

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
function periodos() {
    const hoje = new Date();
    const ini = (a, m, d = 1) => new Date(a, m, d);
    return {
        'mes': ['Este mês', ini(hoje.getFullYear(), hoje.getMonth()), hoje],
        'mes-passado': ['Mês passado', ini(hoje.getFullYear(), hoje.getMonth() - 1), ini(hoje.getFullYear(), hoje.getMonth(), 0)],
        '90': ['Últimos 90 dias', new Date(hoje.getTime() - 89 * 86400000), hoje],
        'ano': ['Este ano', ini(hoje.getFullYear(), 0), hoje],
    };
}

// ---------- colunas e formatos ----------
const pct = v => (v == null ? '—' : v + '%');
const COLUNAS = [
    { k: 'criadas', nome: 'Criadas', fmt: String },
    { k: 'ganhas', nome: 'Ganhas', fmt: String },
    { k: 'valorGanho', nome: 'Valor ganho', fmt: reais, curto: reaisCurto },
    { k: 'perdidas', nome: 'Perdidas', fmt: String },
    { k: 'conversao', nome: 'Conversão', fmt: pct },
    { k: 'ticketMedio', nome: 'Ticket médio', fmt: reais, curto: reaisCurto, opcional: true },
    { k: 'atividades', nome: 'Atividades', fmt: String, opcional: true, soVendedor: true },
    { k: 'ligacoes', nome: 'Ligações', fmt: String, opcional: true, soVendedor: true },
];

function grupos() {
    const g = { vendedor: ['Vendedor', 'vendedores'], origem: ['Origem', 'porOrigem'] };
    if (sessao.campoOp('produto').visivel) g.produto = [sessao.campoOp('produto').rotulo, 'porProduto'];
    if (sessao.campoOp('tipo').visivel) g.tipo = [sessao.campoOp('tipo').rotulo, 'porTipo'];
    return g;
}
const G = grupos();

/** Ordena sem mexer na lista original. Quem não tem valor (conversão "—") vai sempre para o fim. */
function ordenar(linhas, { col, dir }, nomeDe = l => l.vendedor.nome) {
    const s = dir === 'asc' ? 1 : -1;
    const val = l => (col === 'nome' ? nomeDe(l) : l[col]);
    return [...linhas].sort((a, b) => {
        const x = val(a), y = val(b);
        if (x == null || y == null) return (x == null) - (y == null);
        if (col === 'nome') return s * x.localeCompare(y, 'pt-BR');
        return s * (Number(x) - Number(y)) || nomeDe(a).localeCompare(nomeDe(b), 'pt-BR');
    });
}

/** Preferência guardada que não vale mais (coluna que sumiu, agrupamento escondido) volta ao padrão. */
function ajustar() {
    if (!G[pref.agrupar]) pref.agrupar = 'vendedor';
    const cs = COLUNAS.filter(c => pref.agrupar === 'vendedor' || !c.soVendedor);
    if (pref.ordem.col !== 'nome' && !cs.some(c => c.k === pref.ordem.col)) pref.ordem = { ...PADRAO.ordem };
    if (!cs.some(c => c.k === pref.gInd)) pref.gInd = PADRAO.gInd;
    if (!SERIES[pref.eInd]) pref.eInd = PADRAO.eInd;
}
ajustar();

// ---------- dados ----------
const P = periodos();
const campoDe = ref('');
const campoAte = ref('');
async function buscar() {
    if (estado.periodo !== 'outro') { estado.de = iso(P[estado.periodo][1]); estado.ate = iso(P[estado.periodo][2]); }
    const dados = await api.get(`/api/relatorios/vendas?de=${estado.de}&ate=${estado.ate}`);
    campoDe.value = estado.de;
    campoAte.value = estado.ate;
    return dados;
}
const r = ref(inspecao || faturamento ? null : await buscar());
/** Trocar ordem ou gráfico não vai ao servidor; só o período. */
async function recarregar() {
    try { r.value = await buscar(); } catch (e) { aviso(e.message, 'erro'); }
}
function aplicar() {
    if (!campoDe.value || !campoAte.value) return aviso('Escolha as duas datas.', 'erro');
    estado.de = campoDe.value; estado.ate = campoAte.value;
    recarregar();
}

// ---------- o que está na tela ----------
const rotuloGrupo = computed(() => G[pref.agrupar][0]);
const porVendedor = computed(() => pref.agrupar === 'vendedor');
const cols = computed(() => COLUNAS.filter(c => porVendedor.value || !c.soVendedor));
const linhas = computed(() => ordenar(r.value[G[pref.agrupar][1]] || [], pref.ordem));
const T = computed(() => r.value.total);
const linhasTabela = computed(() => [...linhas.value.map(l => ({ l, total: false })), { l: T.value, total: true }]);
const motivos = computed(() => {
    const total = r.value.motivosPerda.reduce((s, m) => s + m.quantidade, 0) || 1;
    return ordenar(r.value.motivosPerda, pref.mOrdem, m => m.motivo).map(m => ({ ...m, p: Math.round(100 * m.quantidade / total) }));
});

function mudou() { guardar(); ajustar(); }
function ordenarPor(qual, col) {
    const atual = pref[qual];
    pref[qual] = atual.col === col ? { col, dir: atual.dir === 'asc' ? 'desc' : 'asc' } : { col, dir: col === 'nome' ? 'asc' : 'desc' };
    mudou();
}

// ---------- gráficos ----------
const ind = computed(() => cols.value.find(c => c.k === pref.gInd) || cols.value.find(c => c.k === PADRAO.gInd));
const todas = computed(() => ordenar(linhas.value, pref.gOrdem === 'nome' ? { col: 'nome', dir: 'asc' } : { col: ind.value.k, dir: pref.gOrdem }));
const mostradas = computed(() => (pref.gQtd === 'todos' ? todas.value : todas.value.slice(0, Number(pref.gQtd))));
const itensBarras = computed(() => mostradas.value.map(l => ({
    rotulo: l.vendedor.nome, valor: Number(l[ind.value.k] || 0), texto: (ind.value.curto || ind.value.fmt)(l[ind.value.k]),
    dica: `${l.vendedor.nome}: ${ind.value.fmt(l[ind.value.k])}`,
})));
const temMovimento = computed(() => r.value.evolucao.some(p => Number(p[pref.eInd]) > 0));
/** Seletores dos dois gráficos: [rótulo, chave da preferência, [[valor, nome]...]]. */
const controlesBarras = computed(() => [
    ['Indicador', 'gInd', cols.value.map(c => [c.k, c.nome])],
    ['Ordem', 'gOrdem', [['desc', 'Maior primeiro'], ['asc', 'Menor primeiro'], ['nome', 'Nome (A–Z)']]],
    ['Mostrar', 'gQtd', [['5', '5'], ['10', '10'], ['20', '20'], ['todos', 'Todos']]],
]);
const controlesEvolucao = [
    ['Indicador', 'eInd', Object.entries(SERIES).map(([k, [nome]]) => [k, nome])],
    ['Tipo', 'eTipo', [['linha', 'Linha'], ['colunas', 'Colunas']]],
];

// ---------- planilha ----------
/** CSV com ";" e vírgula decimal (abre direto no Excel em português), na ordem que está na tela. */
function baixarCsv() {
    const texto = v => {
        let t = String(v ?? '');
        if (/^[=+\-@\t\r]/.test(t)) t = "'" + t;   // não deixa virar fórmula na planilha
        return /[";\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
    };
    const numero = v => (v == null ? '' : String(v).replace('.', ','));
    const emLinha = l => [texto(l.vendedor.nome), ...cols.value.map(c => numero(l[c.k]))].join(';');
    const csv = [[rotuloGrupo.value, ...cols.value.map(c => c.nome + (c.k === 'conversao' ? ' (%)' : ''))].map(texto).join(';'),
        ...linhas.value.map(emLinha), emLinha(r.value.total)].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }));
    a.download = `vendas-por-${pref.agrupar}-${r.value.de}-a-${r.value.ate}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
</script>

<template>
    <Inspecao v-if="inspecao" :params="params.slice(1)" />
    <RelatorioFaturamento v-else-if="faturamento" />
    <template v-else>
        <div class="cabecalho">
            <div><h1>Relatórios</h1><p class="suave">Vendas de {{ data(r.de) }} a {{ data(r.ate) }}</p></div>
        </div>
        <AbasRelatorio aba="vendas" />
        <div class="barra-filtros">
            <label class="filtro-inline"><span class="suave pequeno">Período</span>
                <select v-model="estado.periodo" data-periodo @change="recarregar">
                    <option v-for="(v, k) in P" :key="k" :value="k">{{ v[0] }}</option>
                    <option value="outro">Escolher datas</option>
                </select></label>
            <template v-if="estado.periodo === 'outro'">
                <input v-model="campoDe" type="date" data-de aria-label="De" style="width:auto">
                <input v-model="campoAte" type="date" data-ate aria-label="Até" style="width:auto">
                <button class="botao secundario mini" type="button" data-aplicar @click="aplicar">Aplicar</button>
            </template>
            <label class="filtro-inline"><span class="suave pequeno">Agrupar por</span>
                <select v-model="pref.agrupar" data-pref="agrupar" @change="mudou">
                    <option v-for="(v, k) in G" :key="k" :value="k">{{ v[0] }}</option></select></label>
            <label class="filtro-inline"><input v-model="pref.graficos" type="checkbox" data-pref="graficos" @change="mudou"> Mostrar gráficos</label>
            <button class="botao secundario mini empurra" type="button" data-csv @click="baixarCsv">Baixar planilha (CSV)</button>
        </div>

        <div class="indicadores cinco">
            <div class="cartao indicador"><div class="rotulo-ind">Criadas</div><div class="valor">{{ T.criadas }}</div><div class="detalhe">oportunidades novas</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Ganhas</div><div class="valor">{{ T.ganhas }}</div><div class="detalhe">{{ T.perdidas }} perdida(s)</div></div>
            <div class="cartao indicador destaque"><div class="rotulo-ind">Valor ganho</div><div class="valor">{{ reaisCurto(T.valorGanho) }}</div><div class="detalhe">fechado no período</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Conversão</div><div class="valor">{{ pct(T.conversao) }}</div><div class="detalhe">ganhas ÷ fechadas</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Ticket médio</div><div class="valor">{{ reaisCurto(T.ticketMedio) }}</div><div class="detalhe">por venda ganha</div></div>
        </div>

        <div v-if="pref.graficos" class="grade-2 secoes" style="align-items:start">
            <section class="cartao">
                <h2>{{ ind.nome }} por {{ rotuloGrupo.toLowerCase() }}</h2>
                <div class="controles-grafico">
                    <label v-for="[rotulo, chave, opcoes] in controlesBarras" :key="chave" class="filtro-inline"><span class="suave pequeno">{{ rotulo }}</span>
                        <select v-model="pref[chave]" :data-pref="chave" @change="mudou"><option v-for="[k, nome] in opcoes" :key="k" :value="k">{{ nome }}</option></select></label>
                </div>
                <Barras :itens="itensBarras" vazio="Sem dados no período." />
                <p v-if="mostradas.length < todas.length" class="suave pequeno" style="margin:12px 0 0">Mostrando {{ mostradas.length }} de {{ todas.length }}.</p>
            </section>
            <section class="cartao">
                <h2>{{ SERIES[pref.eInd][0] }} por {{ TRECHO[r.agrupamento] }}</h2>
                <div class="controles-grafico">
                    <label v-for="[rotulo, chave, opcoes] in controlesEvolucao" :key="chave" class="filtro-inline"><span class="suave pequeno">{{ rotulo }}</span>
                        <select v-model="pref[chave]" :data-pref="chave" @change="mudou"><option v-for="[k, nome] in opcoes" :key="k" :value="k">{{ nome }}</option></select></label>
                </div>
                <GraficoEvolucao v-if="temMovimento" :r="r" :ind="pref.eInd" :tipo="pref.eTipo" />
                <p v-else class="suave">Sem movimento no período.</p>
                <details class="ver-numeros"><summary>Ver números</summary>
                    <div class="tabela-rolagem"><table>
                        <thead><tr><th>{{ TRECHO[r.agrupamento] }}</th><th class="num">Criadas</th><th class="num">Ganhas</th><th class="num">Perdidas</th><th class="num">Valor ganho</th></tr></thead>
                        <tbody><tr v-for="p in r.evolucao" :key="p.inicio"><td>{{ rotuloTrecho(p.inicio, r.agrupamento, true) }}</td>
                            <td class="num">{{ p.criadas }}</td><td class="num">{{ p.ganhas }}</td><td class="num">{{ p.perdidas }}</td><td class="num">{{ reais(p.valorGanho) }}</td></tr></tbody>
                    </table></div>
                </details>
            </section>
        </div>

        <section class="cartao" style="padding:8px 12px">
            <div class="tabela-rolagem alta"><table data-tab="ordem">
                <thead><tr>
                    <ThOrdenar k="nome" :nome="rotuloGrupo" :ordem="pref.ordem" @ordenar="col => ordenarPor('ordem', col)" />
                    <ThOrdenar v-for="c in cols" :key="c.k" :k="c.k" :nome="c.nome" :ordem="pref.ordem" :classe="'num' + (c.opcional ? ' opcional' : '')"
                               @ordenar="col => ordenarPor('ordem', col)" />
                </tr></thead>
                <tbody>
                    <tr v-for="(x, i) in linhasTabela" :key="i" :style="x.total ? 'background:var(--nevoa)' : null">
                        <td><component :is="x.total ? 'strong' : 'span'">{{ x.l.vendedor.nome }}</component></td>
                        <td v-for="c in cols" :key="c.k" class="num" :class="{ opcional: c.opcional }"><component :is="x.total ? 'strong' : 'span'">{{ c.fmt(x.l[c.k]) }}</component></td>
                    </tr>
                </tbody>
            </table></div>
            <p class="suave pequeno" style="margin:8px 12px">Clique no título de uma coluna para ordenar. Conversão = ganhas ÷ (ganhas + perdidas) fechadas no período.{{ porVendedor ? ' Atividades = concluídas no período.' : '' }}</p>
        </section>

        <section class="cartao">
            <h2>Motivos de perda</h2>
            <div v-if="r.motivosPerda.length" class="tabela-rolagem"><table data-tab="mOrdem">
                <thead><tr>
                    <ThOrdenar k="nome" nome="Motivo" :ordem="pref.mOrdem" @ordenar="col => ordenarPor('mOrdem', col)" />
                    <ThOrdenar k="quantidade" nome="Oportunidades" :ordem="pref.mOrdem" classe="num" @ordenar="col => ordenarPor('mOrdem', col)" />
                    <th class="opcional">% das perdas</th>
                    <ThOrdenar k="valor" nome="Valor perdido" :ordem="pref.mOrdem" classe="num" @ordenar="col => ordenarPor('mOrdem', col)" />
                </tr></thead>
                <tbody><tr v-for="m in motivos" :key="m.motivo"><td>{{ m.motivo }}</td><td class="num">{{ m.quantidade }}</td>
                    <td class="opcional"><div class="barra-pct"><div class="trilha-pct"><span :style="{ width: m.p + '%' }"></span></div><em>{{ m.p }}%</em></div></td>
                    <td class="num">{{ reais(m.valor) }}</td></tr></tbody>
            </table></div>
            <p v-else class="suave">Nenhuma oportunidade perdida no período.</p>
        </section>
    </template>
</template>
