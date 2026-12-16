<!-- Gráfico do BI em SVG puro (sem biblioteca): barras, linhas ou pizza.

         <BiGrafico tipo="barras" :categorias="['Site', 'Indicação']" :series="[{ nome: 'Valor', valores: [400, 1000] }]" :fmt="reais" />

     Um eixo só (uma medida por gráfico). As cores das séries seguem uma ordem fixa; com uma série só, não há legenda.
     A tabela logo abaixo, na tela, é a versão em texto dos mesmos números. -->
<script setup>
import { computed, ref } from 'vue';

const props = defineProps({
    tipo: { type: String, required: true },          // 'barras' | 'linhas' | 'pizza'
    categorias: { type: Array, required: true },
    series: { type: Array, required: true },         // [{ nome, valores: [n | null] }]
    fmt: { type: Function, required: true },
    fmtCurto: { type: Function, default: null },
});

const L = 860, A = 250, M = { e: 64, d: 16, c: 12, b: 34 };
const cor = i => `var(--bi-s${(i % 8) + 1})`;
const curto = v => (props.fmtCurto || props.fmt)(v);

const escala = computed(() => {
    const todos = props.series.flatMap(s => s.valores).filter(v => v != null);
    let max = Math.max(0, ...todos), min = Math.min(0, ...todos);
    if (max === min) max = min + 1;
    const bruto = (max - min) / 4, pot = 10 ** Math.floor(Math.log10(bruto));
    const passo = [1, 2, 2.5, 5, 10].map(m => m * pot).find(p => p >= bruto) || bruto;
    min = Math.floor(min / passo) * passo; max = Math.ceil(max / passo) * passo;
    const marcas = [];
    for (let v = min; v <= max + passo / 2; v += passo) marcas.push(Math.round(v * 100) / 100);
    const y = v => M.c + (A - M.c - M.b) * (1 - (v - min) / (max - min));
    return { marcas, y, zero: y(0) };
});
const faixa = computed(() => (L - M.e - M.d) / Math.max(props.categorias.length, 1));
const xCentro = i => M.e + faixa.value * (i + 0.5);
/** Rótulos do eixo: pula alguns quando não cabem. */
const pulo = computed(() => Math.max(1, Math.ceil(props.categorias.length / Math.floor((L - M.e - M.d) / 60))));
/** Corta o rótulo no que cabe no espaço dele (uns 7 px por letra). */
const corta = t => { const n = Math.max(4, Math.floor((faixa.value * pulo.value) / 7.4) - 1); return String(t).length > n ? String(t).slice(0, n - 1) + '…' : t; };

const barras = computed(() => {
    const n = props.series.length, larg = Math.min(48, (faixa.value * 0.76) / n), e = escala.value;
    return props.series.flatMap((s, si) => s.valores.map((v, ci) => {
        if (v == null) return null;
        const x = xCentro(ci) - (larg * n) / 2 + larg * si + 1, y = Math.min(e.y(v), e.zero), h = Math.max(Math.abs(e.y(v) - e.zero), 1);
        return { x, y, w: Math.max(larg - 2, 1), h, si, ci, v };
    })).filter(Boolean);
});
const linhas = computed(() => props.series.map((s, si) => {
    const pts = s.valores.map((v, ci) => (v == null ? null : { x: xCentro(ci), y: escala.value.y(v), si, ci, v })).filter(Boolean);
    return { si, pts, d: pts.map((p, i) => (i ? 'L' : 'M') + p.x.toFixed(1) + ' ' + p.y.toFixed(1)).join(' ') };
}));
const fatias = computed(() => {
    const vals = (props.series[0]?.valores || []).map((v, i) => ({ v: Math.max(Number(v) || 0, 0), i })).filter(f => f.v > 0);
    const total = vals.reduce((s, f) => s + f.v, 0) || 1, R = 105, cx = 115, cy = A / 2;
    let a = -Math.PI / 2;
    return vals.map(f => {
        const fim = a + (f.v / total) * Math.PI * 2, grande = fim - a > Math.PI ? 1 : 0;
        const p = (ang, r) => `${(cx + r * Math.cos(ang)).toFixed(1)} ${(cy + r * Math.sin(ang)).toFixed(1)}`;
        const d = vals.length === 1
            ? `M ${cx - R} ${cy} a ${R} ${R} 0 1 0 ${R * 2} 0 a ${R} ${R} 0 1 0 ${-R * 2} 0`
            : `M ${cx} ${cy} L ${p(a, R)} A ${R} ${R} 0 ${grande} 1 ${p(fim, R)} Z`;
        a = fim;
        return { d, i: f.i, v: f.v, pct: Math.round((f.v / total) * 1000) / 10 };
    });
});

// ---------- dica ao passar o mouse ----------
const dica = ref(null);
const caixa = ref(null);
function mostrar(ev, ci, si) {
    const r = caixa.value.getBoundingClientRect();
    const itens = props.tipo === 'pizza'
        ? [{ nome: props.categorias[ci], v: props.series[0].valores[ci], cor: cor(ci) }]
        : props.series.map((s, i) => ({ nome: s.nome, v: s.valores[ci], cor: cor(i), forte: i === si })).filter(i => i.v != null);
    dica.value = { x: Math.min(ev.clientX - r.left + 12, r.width - 220), y: ev.clientY - r.top + 12, titulo: props.tipo === 'pizza' ? null : props.categorias[ci], itens };
}
</script>

<template>
    <div ref="caixa" class="bi-grafico" @mouseleave="dica = null">
        <div v-if="tipo !== 'pizza' && series.length > 1" class="bi-legenda">
            <span v-for="(s, i) in series" :key="i"><i :style="{ background: cor(i) }"></i>{{ s.nome }}</span>
        </div>
        <svg v-if="tipo !== 'pizza'" :viewBox="`0 0 ${L} ${A}`" role="img" :aria-label="'Gráfico de ' + tipo + '. Os números estão na tabela abaixo.'">
            <g v-for="m in escala.marcas" :key="m">
                <line :x1="M.e" :x2="L - M.d" :y1="escala.y(m)" :y2="escala.y(m)" class="bi-grade" :class="{ zero: m === 0 }" />
                <text :x="M.e - 8" :y="escala.y(m) + 4" text-anchor="end" class="bi-eixo">{{ curto(m) }}</text>
            </g>
            <template v-for="(c, i) in categorias" :key="'c' + i">
                <text v-if="i % pulo === 0" :x="xCentro(i)" :y="A - M.b + 18" text-anchor="middle" class="bi-eixo">{{ corta(c) }}<title>{{ c }}</title></text>
            </template>
            <template v-if="tipo === 'barras'">
                <rect v-for="(b, i) in barras" :key="i" :x="b.x" :y="b.y" :width="b.w" :height="b.h" rx="3" :fill="cor(b.si)"
                      @mousemove="mostrar($event, b.ci, b.si)" />
            </template>
            <template v-else>
                <path v-for="l in linhas" :key="l.si" :d="l.d" fill="none" :stroke="cor(l.si)" stroke-width="2" stroke-linejoin="round" />
                <template v-for="l in linhas" :key="'p' + l.si">
                    <circle v-for="p in l.pts" :key="p.ci" :cx="p.x" :cy="p.y" r="4" :fill="cor(l.si)" class="bi-ponto" @mousemove="mostrar($event, p.ci, p.si)" />
                </template>
                <!-- alvo maior que o ponto, para o mouse achar -->
                <rect v-for="(c, i) in categorias" :key="'h' + i" :x="xCentro(i) - faixa / 2" :y="M.c" :width="faixa" :height="A - M.c - M.b" fill="transparent"
                      @mousemove="mostrar($event, i, -1)" />
            </template>
        </svg>
        <div v-else class="bi-pizza">
            <svg :viewBox="`0 0 230 ${A}`" role="img" aria-label="Gráfico de pizza. Os números estão na legenda e na tabela abaixo.">
                <path v-for="f in fatias" :key="f.i" :d="f.d" :fill="cor(f.i)" class="bi-fatia" @mousemove="mostrar($event, f.i, 0)" />
            </svg>
            <ul class="bi-legenda coluna">
                <li v-for="f in fatias" :key="f.i"><i :style="{ background: cor(f.i) }"></i><span>{{ categorias[f.i] }}</span><b>{{ fmt(f.v) }}</b><em>{{ String(f.pct).replace('.', ',') }}%</em></li>
            </ul>
        </div>
        <div v-if="dica" class="bi-dica" :style="{ left: dica.x + 'px', top: dica.y + 'px' }">
            <strong v-if="dica.titulo">{{ dica.titulo }}</strong>
            <div v-for="(i, k) in dica.itens" :key="k" :class="{ forte: i.forte }"><i :style="{ background: i.cor }"></i>{{ i.nome }}<b>{{ fmt(i.v) }}</b></div>
        </div>
    </div>
</template>

<style>
.bi-grafico {
    position: relative;
    --bi-s1: #257de0; --bi-s2: #f47230; --bi-s3: #00b894; --bi-s4: #f2a600; --bi-s5: #ee7fac; --bi-s6: #008a17; --bi-s7: #6a4ce2; --bi-s8: #ec4647;
}
:root[data-tema="escuro"] .bi-grafico {
    --bi-s1: #338ced; --bi-s2: #e76624; --bi-s3: #00a888; --bi-s4: #d28e05; --bi-s5: #e24d8b; --bi-s6: #0aac23; --bi-s7: #9887ef; --bi-s8: #eb6263;
}
@media (prefers-color-scheme: dark) {
    :root:not([data-tema="claro"]):not([data-tema="escuro"])[data-tema-auto] .bi-grafico {
        --bi-s1: #338ced; --bi-s2: #e76624; --bi-s3: #00a888; --bi-s4: #d28e05; --bi-s5: #e24d8b; --bi-s6: #0aac23; --bi-s7: #9887ef; --bi-s8: #eb6263;
    }
}
.bi-grafico { max-width: 820px; }
.bi-grafico svg { width: 100%; height: auto; display: block; }
.bi-grade { stroke: var(--linha); stroke-width: 1; }
.bi-grade.zero { stroke: var(--borda-hover); }
.bi-eixo { font: 12px Inter, sans-serif; fill: var(--texto-suave); }
.bi-ponto, .bi-fatia { stroke: var(--superficie); stroke-width: 2; }
.bi-legenda { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; color: var(--texto); margin: 0 0 8px; padding: 0; list-style: none; }
.bi-legenda i, .bi-dica i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; }
.bi-legenda.coluna { flex-direction: column; flex-wrap: nowrap; gap: 6px; min-width: 240px; }
.bi-legenda, .bi-legenda li { background: none; border: 0; }
.bi-legenda.coluna li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto 52px; align-items: center; gap: 4px; }
.bi-legenda.coluna b { font-variant-numeric: tabular-nums; color: var(--titulo); }
.bi-legenda.coluna em { font-style: normal; text-align: right; color: var(--texto-suave); font-variant-numeric: tabular-nums; }
.bi-pizza { display: flex; flex-wrap: wrap; align-items: center; gap: 24px; }
.bi-pizza svg { width: 210px; max-width: 100%; flex: none; }
.bi-dica {
    position: absolute; z-index: 5; pointer-events: none; min-width: 160px; max-width: 220px; padding: 8px 10px; font-size: 13px;
    background: var(--superficie); color: var(--texto); border: 1px solid var(--borda-campo); border-radius: 6px; box-shadow: 0 4px 14px rgba(0, 0, 0, .14);
}
.bi-dica strong { display: block; margin-bottom: 4px; color: var(--titulo); }
.bi-dica div { display: flex; align-items: center; gap: 2px; }
.bi-dica div b { margin-left: auto; padding-left: 10px; font-variant-numeric: tabular-nums; }
.bi-dica div.forte { font-weight: 600; }
@media print { .bi-dica { display: none; } }
</style>
