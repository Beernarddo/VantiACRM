<!-- Ficha do cliente > Faturamento: quanto o cliente PAGOU mês a mês. O último mês em destaque, a variação contra
     o mês anterior e contra o mesmo mês do ano passado (seta + sinal + texto, nunca só a cor), as médias e um
     gráfico de barras dos últimos 13 meses em SVG puro, com a mesma informação numa tabela ("ver em tabela").
     Só aparece para quem cuida do cliente (gestão, o responsável, ou cliente sem responsável): a API devolve
     podeVer=false para os demais e o bloco some.

         <FaturamentoCliente :organizacao-id="id" /> -->
<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { reais, reaisCurto } from '@/util/formato.js';
import { abrirModal } from '@/util/modais.js';
import FormFaturamento from './FormFaturamento.vue';
import { difTexto, mesCurto, mesLongo, pctTexto, sentido, somarMeses } from './faturamento-comum.js';

const props = defineProps({ organizacaoId: { type: Number, required: true } });

const d = ref(null);
const erro = ref('');
async function carregar() {
    try { d.value = await api.get(`/api/organizacoes/${props.organizacaoId}/faturamento?meses=13`); erro.value = ''; }
    catch (e) { erro.value = e.message; }
}
// Sem "await": a ficha não espera (nem quebra) por causa deste bloco.
carregar();

async function lancar(mes) { if (await abrirModal(FormFaturamento, { organizacaoId: props.organizacaoId, mes: mes || '' })) carregar(); }

const temDado = computed(() => !!d.value?.ultimoMes);
const meses = computed(() => d.value?.meses ?? []);

/** As duas comparações do topo, já em texto. */
const comparacoes = computed(() => {
    if (!temDado.value) return [];
    const u = d.value.ultimoMes;
    return [
        ['Contra o mês anterior', d.value.variacaoMesAnterior, d.value.valorMesAnterior, somarMeses(u, -1)],
        ['Contra o mesmo mês do ano passado', d.value.variacaoAnoAnterior, d.value.valorAnoAnterior, somarMeses(u, -12)],
    ].map(([titulo, v, base, mes]) => ({ titulo, v, base, mes, s: v ? sentido(v.valor) : null }));
});

/** Linhas da tabela alternativa: mês, valor e a variação contra o mês de antes na série. */
const linhas = computed(() => meses.value.map((p, i) => {
    const antes = i > 0 ? meses.value[i - 1].valor : null;
    const dif = p.valor == null || antes == null ? null : Number(p.valor) - Number(antes);
    const pct = dif == null || Number(antes) === 0 ? null : 100 * dif / Number(antes);
    return { ...p, dif, pct, s: dif == null ? null : sentido(dif) };
}));

// ---------- gráfico (SVG na largura da caixa) ----------
const caixa = ref(null);
const largura = ref(0);
let observador = null;
onMounted(() => {
    observador = new ResizeObserver(() => { if (caixa.value && caixa.value.clientWidth !== largura.value) largura.value = caixa.value.clientWidth; });
    // A caixa só existe depois que os dados chegam; se já chegou, mede agora (senão, o ligarCaixa mede).
    if (caixa.value) { largura.value = caixa.value.clientWidth; observador.observe(caixa.value); }
});
onUnmounted(() => observador?.disconnect());
/** A caixa do gráfico entra na tela depois da primeira carga: liga a medição quando ela aparece. */
function ligarCaixa(el) {
    caixa.value = el;
    if (el && observador) { largura.value = el.clientWidth; observador.observe(el); }
}

/** Topo e passo "redondos" para o eixo (4 divisões, mais ou menos). */
function escala(max) {
    const bruto = (max || 1) / 4, pot = 10 ** Math.floor(Math.log10(bruto));
    const passo = [1, 2, 2.5, 5, 10].map(m => m * pot).find(p => p >= bruto);
    return { passo, topo: Math.ceil(max / passo - 1e-9) * passo || passo };
}
const f = v => v.toFixed(1);

const g = computed(() => {
    const pts = meses.value, n = pts.length || 1;
    const L = Math.max(largura.value, 260), A = 220, m = { e: 62, d: 8, t: 12, b: 26 };
    const larg = L - m.e - m.d, alt = A - m.t - m.b, base = m.t + alt;
    const { passo, topo } = escala(Math.max(0, ...pts.map(p => Number(p.valor || 0))));
    const banda = larg / n, w = Math.min(28, Math.max(3, banda - 6));
    const y = v => base - alt * v / topo;
    const grade = [];
    for (let t = 0; t <= topo + 1e-9; t += passo) grade.push({ t, y: f(y(t)), yTexto: f(y(t) + 4), texto: reaisCurto(t) });
    // Rótulo do mês em todas as barras se couber; senão, de 2 em 2 (ou mais), sempre mostrando o último.
    const cada = Math.ceil(n / Math.max(1, Math.floor(larg / 46)));
    const cols = pts.map((p, i) => {
        const v = Number(p.valor || 0), cx = m.e + banda * (i + .5), x0 = cx - w / 2, x1 = x0 + w, y0 = y(v);
        const c = Math.min(4, w / 2, base - y0);   // topo arredondado, base reta no eixo
        return {
            i, mes: p.mes, cx: f(cx), x: f(m.e + banda * i), rotulo: (n - 1 - i) % cada === 0,
            d: v > 0 ? `M${f(x0)},${base}V${f(y0 + c)}Q${f(x0)},${f(y0)} ${f(x0 + c)},${f(y0)}H${f(x1 - c)}Q${f(x1)},${f(y0)} ${f(x1)},${f(y0 + c)}V${base}Z` : '',
            dica: `${mesLongo(p.mes)}: ${p.valor == null ? 'sem lançamento' : reais(p.valor)}`,
        };
    });
    return { L, A, m, base, banda: f(banda), alt: f(alt), grade, cols };
});
const rotuloGrafico = computed(() => (meses.value.length
    ? `Faturamento mensal de ${mesLongo(meses.value[0].mes)} a ${mesLongo(meses.value[meses.value.length - 1].mes)}. Os valores estão em "Ver em tabela".` : ''));
</script>

<template>
    <section v-if="erro || (d && d.podeVer)" class="cartao" data-faturamento>
        <div class="cabecalho" style="margin-bottom:8px">
            <div><h2 style="margin:0">Faturamento</h2>
                <p v-if="d" class="suave" style="margin:2px 0 0">{{ temDado ? 'O que o cliente pagou mês a mês. Último mês com lançamento: ' + mesLongo(d.ultimoMes) + '.' : 'O que o cliente pagou mês a mês.' }}</p></div>
            <button v-if="d && d.podeEditar" class="botao secundario mini" type="button" data-lancar @click="lancar()">+ Lançar mês</button>
        </div>
        <p v-if="erro" class="suave">Não foi possível carregar o faturamento: {{ erro }} <button class="link" type="button" @click="carregar">tentar de novo</button></p>
        <p v-else-if="!temDado" class="suave">Nenhum faturamento lançado. Ele chega pela integração (Configurações &gt; Integrações) ou pelo botão "Lançar mês".</p>
        <template v-else>
            <div class="fat-topo">
                <div class="fat-destaque" data-ultimo>
                    <span>{{ mesCurto(d.ultimoMes) }}</span>
                    <strong>{{ reais(d.valorUltimoMes) }}</strong>
                </div>
                <div v-for="c in comparacoes" :key="c.titulo" class="fat-comparacao" data-comparacao>
                    <span>{{ c.titulo }}</span>
                    <template v-if="c.v">
                        <strong :class="c.s.classe"><span aria-hidden="true">{{ c.s.seta }}</span><span class="so-leitor">{{ c.s.lido }} </span>
                            {{ c.v.pct != null ? pctTexto(c.v.pct) : difTexto(c.v.valor) }}</strong>
                        <div class="suave pequeno">{{ c.v.pct != null ? difTexto(c.v.valor) + ' · ' : '' }}{{ mesCurto(c.mes) }}: {{ reais(c.base) }}</div>
                    </template>
                    <template v-else><strong class="suave">—</strong><div class="suave pequeno">sem lançamento em {{ mesCurto(c.mes) }}</div></template>
                </div>
                <div class="fat-comparacao"><span>Média de 3 meses</span><strong>{{ reais(d.media3Meses) }}</strong></div>
                <div class="fat-comparacao"><span>Média de 12 meses</span><strong>{{ reais(d.media12Meses) }}</strong></div>
            </div>

            <div :ref="ligarCaixa" class="grafico-evolucao fat-grafico" data-grafico>
                <svg :width="g.L" :height="g.A" :viewBox="`0 0 ${g.L} ${g.A}`" role="img" :aria-label="rotuloGrafico">
                    <template v-for="t in g.grade" :key="'g' + t.t">
                        <line class="grade" :class="{ base: t.t === 0 }" :x1="g.m.e" :x2="g.L - g.m.d" :y1="t.y" :y2="t.y" />
                        <text :x="g.m.e - 8" :y="t.yTexto" text-anchor="end">{{ t.texto }}</text>
                    </template>
                    <!-- Cada mês é uma faixa inteira (alvo maior que a barra): passar o mouse em qualquer altura mostra o valor. -->
                    <g v-for="c in g.cols" :key="c.mes" class="fat-mes" :data-mes="c.mes">
                        <title>{{ c.dica }}</title>
                        <rect class="fat-faixa" :x="c.x" :y="g.m.t" :width="g.banda" :height="g.alt" />
                        <path v-if="c.d" class="col" :d="c.d" />
                        <text v-if="c.rotulo" :x="c.cx" :y="g.A - 6" text-anchor="middle">{{ mesCurto(c.mes) }}</text>
                    </g>
                </svg>
            </div>

            <details class="ver-numeros" data-tabela><summary>Ver em tabela</summary>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Mês</th><th class="num">Faturamento</th><th class="num">Contra o mês anterior</th><th v-if="d.podeEditar"></th></tr></thead>
                    <tbody><tr v-for="p in linhas" :key="p.mes">
                        <td>{{ mesLongo(p.mes) }}</td>
                        <td class="num"><template v-if="p.valor != null">{{ reais(p.valor) }}</template><span v-else class="suave">sem lançamento</span></td>
                        <td class="num"><template v-if="p.s"><span :class="p.s.classe"><span aria-hidden="true">{{ p.s.seta }}</span><span class="so-leitor">{{ p.s.lido }} </span>
                            {{ p.pct != null ? pctTexto(p.pct) : difTexto(p.dif) }}</span></template><span v-else class="suave">—</span></td>
                        <td v-if="d.podeEditar" style="text-align:right"><button class="link" type="button" @click="lancar(p.mes)">corrigir</button></td>
                    </tr></tbody>
                </table></div>
            </details>

            <template v-if="d.porContrato.length > 1 || d.porContrato.some(c => c.contratoId)">
                <h3 class="fat-subtitulo">{{ mesLongo(d.ultimoMes) }} por contrato</h3>
                <div class="tabela-rolagem"><table data-por-contrato>
                    <thead><tr><th>Contrato / produto</th><th class="num">Faturado</th><th class="num opcional">% do mês</th></tr></thead>
                    <tbody><tr v-for="(c, i) in d.porContrato" :key="i">
                        <td><template v-if="c.contratoId"><span class="forte">{{ c.produto }}</span><span v-if="c.numero" class="suave pequeno"> · nº {{ c.numero }}</span></template>
                            <span v-else class="suave">Sem contrato</span></td>
                        <td class="num">{{ reais(c.valor) }}</td>
                        <td class="num opcional">{{ Number(d.valorUltimoMes) > 0 ? Math.round(100 * Number(c.valor) / Number(d.valorUltimoMes)) + '%' : '—' }}</td>
                    </tr></tbody>
                </table></div>
            </template>
        </template>
    </section>
</template>
