<!-- Gráfico de evolução do relatório de vendas (o antigo desenharEvolucao de telas/relatorios.js): linha ou
     colunas de uma série só, em SVG, na largura da caixa. Passar o mouse (ou as setas) mostra os números.

         <GraficoEvolucao :r="r" :ind="pref.eInd" :tipo="pref.eTipo" />

     r: o relatório (/api/relatorios/vendas: evolucao, agrupamento, de, ate); ind: chave de SERIES;
     tipo: 'linha' | 'colunas'. -->
<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { data } from '@/util/formato.js';
import { SERIES, TRECHO, rotuloTrecho } from './relatorios-comum.js';

const props = defineProps({
    r: { type: Object, required: true },
    ind: { type: String, required: true },
    tipo: { type: String, default: 'linha' },
});

const caixa = ref(null);
const desenho = ref(null);
const dica = ref(null);
const largura = ref(0);
/** Ponto em destaque (fica lembrado ao esconder, para o foco voltar ao mesmo lugar). */
const atual = ref(-1);
const visivel = ref(false);
const esquerda = ref(0);

let observador = null;
onMounted(() => {
    largura.value = caixa.value.clientWidth;
    observador = new ResizeObserver(() => { if (caixa.value && caixa.value.clientWidth !== largura.value) largura.value = caixa.value.clientWidth; });
    observador.observe(caixa.value);
});
onUnmounted(() => observador?.disconnect());

/** Topo e passo "redondos" para o eixo (4 divisões, mais ou menos). */
function escala(max, inteiro) {
    const bruto = max / 4, pot = 10 ** Math.floor(Math.log10(bruto));
    let passo = [1, 2, 2.5, 5, 10].map(m => m * pot).find(p => p >= bruto);
    if (inteiro) passo = Math.max(1, Math.ceil(passo));
    return { passo, topo: Math.ceil(max / passo - 1e-9) * passo };
}
const f = v => v.toFixed(1);

/** Toda a geometria do desenho, refeita quando mudam os dados, a série, o tipo ou a largura. */
const g = computed(() => {
    const pts = props.r.evolucao, k = props.ind, [nome, , curto] = SERIES[k];
    const vals = pts.map(p => Number(p[k]));
    const n = pts.length, colunas = props.tipo === 'colunas';
    const L = Math.max(largura.value, 260), A = 240, m = { e: 58, d: 20, t: 12, b: 26 };
    const larg = L - m.e - m.d, alt = A - m.t - m.b, base = m.t + alt;
    const { passo, topo } = escala(Math.max(...vals), k !== 'valorGanho');
    const banda = larg / n;
    const x = i => m.e + (colunas || n === 1 ? banda * (i + .5) : larg * i / (n - 1));
    const y = v => base - alt * v / topo;

    const grade = [];
    for (let t = 0; t <= topo + 1e-9; t += passo) grade.push({ t, y: f(y(t)), yTexto: f(y(t) + 4), texto: curto(t) });
    const cada = Math.ceil(n / Math.max(1, Math.floor(larg / 60)));
    const rotulos = pts.map((p, i) => ({ i, x: f(x(i)), texto: rotuloTrecho(p.inicio, props.r.agrupamento) })).filter(o => o.i % cada === 0);

    const cols = [];
    let caminho = '', area = '';
    if (colunas) {
        const w = Math.min(24, Math.max(2, banda - 2));
        vals.forEach((v, i) => {
            if (v <= 0) return;
            const x0 = x(i) - w / 2, x1 = x0 + w, y0 = y(v), c = Math.min(4, w / 2, base - y0);
            cols.push({ i, d: `M${f(x0)},${base}V${f(y0 + c)}Q${f(x0)},${f(y0)} ${f(x0 + c)},${f(y0)}H${f(x1 - c)}Q${f(x1)},${f(y0)} ${f(x1)},${f(y0 + c)}V${base}Z` });
        });
    } else {
        caminho = vals.map((v, i) => `${i ? 'L' : 'M'}${f(x(i))},${f(y(v))}`).join('');
        area = `${caminho}L${f(x(n - 1))},${base}L${f(x(0))},${base}Z`;
    }
    const pontos = vals.map((v, i) => ({ i, cx: f(x(i)), cy: f(y(v)) }));
    return { pts, nome, n, colunas, L, A, m, larg, base, banda, x, grade, rotulos, cols, caminho, area, pontos };
});

const rotulo = computed(() => `${g.value.nome} por ${TRECHO[props.r.agrupamento]}, de ${data(props.r.de)} a ${data(props.r.ate)}. Use as setas para percorrer.`);
const ponto = computed(() => (atual.value >= 0 ? g.value.pts[atual.value] : null));

// Mudou o desenho (dados, série, tipo ou largura): começa sem destaque, como o antigo ao redesenhar.
watch(() => [props.r, props.ind, props.tipo, largura.value], () => { atual.value = -1; visivel.value = false; });

async function mostrar(i) {
    atual.value = Math.max(0, Math.min(g.value.n - 1, i));
    visivel.value = true;
    await nextTick();   // a dica precisa estar na tela para medir a largura
    if (!dica.value || atual.value < 0) return;
    const px = g.value.x(atual.value), lado = dica.value.offsetWidth;
    esquerda.value = px + 14 + lado > g.value.L ? Math.max(0, px - 14 - lado) : px + 14;
}
function esconder() { visivel.value = false; }

function moveu(e) {
    const { m, banda, larg, n, colunas } = g.value;
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    mostrar(colunas || n === 1 ? Math.floor((px - m.e) / banda) : Math.round((px - m.e) / (larg / (n - 1))));
}
function saiu() { if (document.activeElement !== desenho.value) esconder(); }
function focou() { mostrar(atual.value < 0 ? g.value.n - 1 : atual.value); }
function tecla(e) {
    const passoTecla = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (passoTecla) { e.preventDefault(); mostrar(atual.value + passoTecla); }
    else if (e.key === 'Home') { e.preventDefault(); mostrar(0); }
    else if (e.key === 'End') { e.preventDefault(); mostrar(g.value.n - 1); }
}
</script>

<template>
    <div ref="caixa" class="grafico-evolucao" data-evolucao>
        <svg ref="desenho" :width="g.L" :height="g.A" :viewBox="`0 0 ${g.L} ${g.A}`" tabindex="0" role="img" :aria-label="rotulo"
             @pointermove="moveu" @pointerleave="saiu" @focus="focou" @blur="esconder" @keydown="tecla">
            <template v-for="t in g.grade" :key="'g' + t.t">
                <line class="grade" :class="{ base: t.t === 0 }" :x1="g.m.e" :x2="g.L - g.m.d" :y1="t.y" :y2="t.y" />
                <text :x="g.m.e - 8" :y="t.yTexto" text-anchor="end">{{ t.texto }}</text>
            </template>
            <text v-for="o in g.rotulos" :key="'r' + o.i" :x="o.x" :y="g.A - 6" text-anchor="middle">{{ o.texto }}</text>
            <template v-if="g.colunas">
                <path v-for="c in g.cols" :key="'c' + c.i" class="col" :class="{ ativa: visivel && c.i === atual }" :data-i="c.i" :d="c.d" />
            </template>
            <template v-else>
                <template v-if="g.n > 1"><path class="area" :d="g.area" /><path class="serie" :d="g.caminho" /></template>
                <template v-if="g.n <= 31"><circle v-for="p in g.pontos" :key="'p' + p.i" class="ponto" :cx="p.cx" :cy="p.cy" r="4" /></template>
                <template v-if="visivel && atual >= 0">
                    <line class="mira" :x1="g.pontos[atual].cx" :x2="g.pontos[atual].cx" :y1="g.m.t" :y2="g.base" />
                    <circle class="ponto foco" :cx="g.pontos[atual].cx" :cy="g.pontos[atual].cy" r="5" />
                </template>
            </template>
        </svg>
        <div ref="dica" class="dica-grafico" :hidden="!visivel || !ponto" :style="{ left: esquerda + 'px' }">
            <template v-if="ponto">
                <div class="quando">{{ rotuloTrecho(ponto.inicio, r.agrupamento, true) }}</div>
                <div v-for="(s, chave) in SERIES" :key="chave" class="lin" :class="{ sel: chave === ind }">{{ s[0] }}<b>{{ s[1](ponto[chave]) }}</b></div>
            </template>
        </div>
    </div>
</template>
