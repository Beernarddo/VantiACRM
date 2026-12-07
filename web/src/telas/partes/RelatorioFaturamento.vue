<!-- Relatórios > Faturamento (#/relatorios/faturamento): o resumo do mês — quanto os clientes pagaram, contra o
     mês anterior e o mesmo mês do ano passado, e quem mais caiu e quem mais subiu (cada linha leva à ficha).
     Sub-tela desenhada por telas/Relatorios.vue. Respeita o escopo de quem vê (a API filtra). -->
<script>
// O mês escolhido sobrevive entre visitas ('' = o último mês com faturamento lançado).
const estado = { mes: '' };
</script>

<script setup>
import { computed, inject, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { reais, reaisCurto } from '@/util/formato.js';
import AbasRelatorio from './AbasRelatorio.vue';
import { difTexto, mesCurto, mesDeHoje, mesLongo, pctTexto, sentido, somarMeses } from './faturamento-comum.js';

const app = inject('app');
const limite = mesDeHoje();

const buscar = () => api.get('/api/faturamento/resumo' + (estado.mes ? '?mes=' + estado.mes : ''));
const r = ref(await buscar());
const campoMes = ref(r.value.mes);

async function irPara(mes) {
    if (!/^\d{4}-\d{2}$/.test(mes || '')) return;
    if (mes > limite) return aviso('O mês não pode ser no futuro.', 'erro');
    estado.mes = mes;
    try { r.value = await buscar(); campoMes.value = r.value.mes; }
    catch (e) { aviso(e.message, 'erro'); campoMes.value = r.value.mes; }
}

/** Os dois cartões de comparação: [rótulo, variação, total da base, mês da base]. */
const comparacoes = computed(() => [
    ['Contra o mês anterior', r.value.variacaoMesAnterior, r.value.totalMesAnterior, r.value.mesAnterior],
    ['Contra o mesmo mês do ano passado', r.value.variacaoAnoAnterior, r.value.totalAnoAnterior, r.value.mesAnoAnterior],
].map(([titulo, v, base, mes]) => ({ titulo, v, base, mes, s: sentido(v.valor), semBase: Number(base) === 0 })));

const listas = computed(() => [
    { chave: 'quedas', titulo: 'Maiores quedas', itens: r.value.quedas,
      nota: `Contra ${mesCurto(r.value.mesAnterior)}, entre quem faturou pelo menos ${reais(r.value.minimoParaQueda)} naquele mês.`,
      vazio: 'Nenhum cliente caiu contra o mês anterior.' },
    { chave: 'altas', titulo: 'Maiores altas', itens: r.value.altas,
      nota: `Contra ${mesCurto(r.value.mesAnterior)}. "Novo" = não tinha faturamento no mês anterior.`,
      vazio: 'Nenhum cliente subiu contra o mês anterior.' },
]);

function abrir(ev, i) {
    if (!ev.target.closest('a, button')) app.ir('organizacao/' + i.organizacaoId);
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Relatórios</h1><p class="suave">Faturamento de {{ mesLongo(r.mes) }}: o que os clientes pagaram no mês</p></div>
    </div>
    <AbasRelatorio aba="faturamento" />
    <div class="barra-filtros">
        <button class="botao secundario mini" type="button" data-mes-antes :aria-label="'Mês anterior: ' + mesLongo(somarMeses(r.mes, -1))" @click="irPara(somarMeses(r.mes, -1))">←</button>
        <label class="filtro-inline"><span class="suave pequeno">Mês</span>
            <input v-model="campoMes" type="month" data-mes :max="limite" style="width:auto" @change="irPara(campoMes)"></label>
        <button class="botao secundario mini" type="button" data-mes-depois :disabled="r.mes >= limite" :aria-label="'Mês seguinte: ' + mesLongo(somarMeses(r.mes, 1))"
                @click="irPara(somarMeses(r.mes, 1))">→</button>
    </div>

    <div class="indicadores">
        <div class="cartao indicador destaque" data-total><div class="rotulo-ind">Faturamento de {{ mesCurto(r.mes) }}</div>
            <div class="valor" :title="reais(r.total)">{{ reaisCurto(r.total) }}</div><div class="detalhe">soma dos clientes no mês</div></div>
        <div v-for="c in comparacoes" :key="c.titulo" class="cartao indicador" data-comparacao><div class="rotulo-ind">{{ c.titulo }}</div>
            <div v-if="c.semBase" class="valor suave">—</div>
            <div v-else class="valor" :class="c.s.classe"><span aria-hidden="true">{{ c.s.seta }}</span><span class="so-leitor">{{ c.s.lido }} </span> {{ pctTexto(c.v.pct) }}</div>
            <div class="detalhe">{{ c.semBase ? 'sem faturamento em ' + mesCurto(c.mes) : difTexto(c.v.valor) + ' · ' + mesCurto(c.mes) + ': ' + reaisCurto(c.base) }}</div></div>
        <div class="cartao indicador" data-clientes><div class="rotulo-ind">Clientes que faturaram</div><div class="valor">{{ r.clientes }}</div>
            <div class="detalhe">{{ r.clientesMesAnterior }} em {{ mesCurto(r.mesAnterior) }}</div></div>
    </div>

    <div class="grade-2 secoes" style="align-items:start">
        <section v-for="l in listas" :key="l.chave" class="cartao" :data-lista="l.chave">
            <h2 style="margin-bottom:2px">{{ l.titulo }}</h2>
            <p class="suave pequeno" style="margin:0 0 8px">{{ l.nota }}</p>
            <div v-if="l.itens.length" class="tabela-rolagem"><table>
                <thead><tr><th>Cliente</th><th class="num opcional">{{ mesCurto(r.mesAnterior) }}</th><th class="num">{{ mesCurto(r.mes) }}</th><th class="num">Variação</th></tr></thead>
                <tbody><tr v-for="i in l.itens" :key="i.organizacaoId" class="clicavel" :data-id="i.organizacaoId" @click="abrir($event, i)">
                    <td><a class="forte" :href="'#/organizacao/' + i.organizacaoId">{{ i.organizacao }}</a>
                        <div class="suave pequeno">{{ i.responsavel?.nome || 'sem responsável' }}</div></td>
                    <td class="num opcional">{{ reais(i.valorMesAnterior) }}</td>
                    <td class="num">{{ reais(i.valor) }}</td>
                    <td class="num"><span :class="sentido(i.variacao).classe"><span aria-hidden="true">{{ sentido(i.variacao).seta }}</span><span class="so-leitor">{{ sentido(i.variacao).lido }} </span>
                        {{ difTexto(i.variacao) }}</span>
                        <div class="pequeno" :class="i.variacaoPct != null ? sentido(i.variacao).classe : 'suave'">{{ i.variacaoPct != null ? pctTexto(i.variacaoPct) : 'novo' }}</div></td>
                </tr></tbody>
            </table></div>
            <p v-else class="suave">{{ r.total || r.totalMesAnterior ? l.vazio : 'Sem faturamento lançado neste mês nem no anterior.' }}</p>
        </section>
    </div>
</template>
