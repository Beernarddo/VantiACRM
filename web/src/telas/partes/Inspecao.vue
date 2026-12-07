<!-- Relatórios > Inspeção do pipeline (#/relatorios/inspecao): o que mudou no período (entrou, avançou, voltou,
     mudou de valor, previsão escorregou, ganhou, perdeu). Para a reunião semanal de vendas. (de telas/inspecao.js)
     Sub-tela desenhada por telas/Relatorios.vue. -->
<script>
// Sobrevive entre visitas (no antigo, `const estado` no topo do módulo).
const estado = { dias: 7, de: null, ate: null, resp: null, tipo: null };
</script>

<script setup>
import { computed, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { reais, data, dataHora } from '@/util/formato.js';
import FiltroResponsavel from '@/componentes/FiltroResponsavel.vue';
import AbasRelatorio from './AbasRelatorio.vue';

defineProps({ params: { type: Array, default: () => [] } });

const TIPOS = {
    CRIADA: { nome: 'Entraram', cor: '', texto: e => `entrou em "${e.depois}"` },
    AVANCOU: { nome: 'Avançaram', cor: 'verde', texto: e => `avançou de "${e.antes}" para "${e.depois}"` },
    VOLTOU: { nome: 'Voltaram', cor: 'ambar', texto: e => `voltou de "${e.antes}" para "${e.depois}"` },
    VALOR_SUBIU: { nome: 'Valor subiu', cor: 'verde', texto: e => `valor de ${reais(e.valorAntes)} para ${reais(e.valorDepois)}` },
    VALOR_CAIU: { nome: 'Valor caiu', cor: 'ambar', texto: e => `valor de ${reais(e.valorAntes)} para ${reais(e.valorDepois)}` },
    ESCORREGOU: { nome: 'Previsão escorregou', cor: 'vermelho', texto: e => `previsão de ${data(e.antes)} para ${data(e.depois)}` },
    ANTECIPOU: { nome: 'Previsão antecipada', cor: 'verde', texto: e => `previsão de ${data(e.antes)} para ${data(e.depois)}` },
    GANHA: { nome: 'Ganhas', cor: 'verde', texto: () => 'ganha' },
    PERDIDA: { nome: 'Perdidas', cor: 'vermelho', texto: e => `perdida${e.depois ? ' · ' + e.depois : ''}` },
    REABERTA: { nome: 'Reabertas', cor: '', texto: e => `reaberta em "${e.depois}"` },
};
const CARTOES = ['CRIADA', 'AVANCOU', 'VOLTOU', 'ESCORREGOU', 'VALOR_SUBIU', 'VALOR_CAIU', 'GANHA', 'PERDIDA'];
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

const dias = ref(estado.dias);
const resp = ref(estado.resp);
const tipo = ref(estado.tipo);
const de = ref('');
const ate = ref('');

async function buscar() {
    if (estado.dias) { const hoje = new Date(); estado.ate = iso(hoje); estado.de = iso(new Date(hoje.getTime() - (estado.dias - 1) * 864e5)); }
    const dados = await api.get(`/api/relatorios/inspecao?de=${estado.de}&ate=${estado.ate}${estado.resp ? '&responsavelId=' + estado.resp : ''}`);
    de.value = estado.de;
    ate.value = estado.ate;
    return dados;
}
const r = ref(await buscar());
async function recarregar() {
    try { r.value = await buscar(); } catch (e) { aviso(e.message, 'erro'); }
}

const eventos = computed(() => (tipo.value ? r.value.eventos.filter(e => e.tipo === tipo.value) : r.value.eventos));

function mudarDias() { estado.dias = Number(dias.value); recarregar(); }
function filtrar(v) { estado.resp = v; recarregar(); }
function escolherTipo(k) { estado.tipo = tipo.value = tipo.value === k ? null : k; recarregar(); }
function aplicar() {
    if (!de.value || !ate.value) return aviso('Escolha as duas datas.', 'erro');
    estado.de = de.value; estado.ate = ate.value;
    recarregar();
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Relatórios</h1><p class="suave">O que mudou no pipeline de {{ data(r.de) }} a {{ data(r.ate) }}.</p></div>
    </div>
    <AbasRelatorio aba="inspecao" />
    <div class="barra-filtros">
        <label class="filtro-inline"><span class="suave pequeno">Período</span>
            <select v-model.number="dias" data-dias @change="mudarDias">
                <option :value="7">Últimos 7 dias</option>
                <option :value="14">Últimos 14 dias</option>
                <option :value="30">Últimos 30 dias</option>
                <option :value="0">Escolher datas</option>
            </select></label>
        <template v-if="!dias">
            <input v-model="de" type="date" data-de aria-label="De" style="width:auto">
            <input v-model="ate" type="date" data-ate aria-label="Até" style="width:auto">
            <button class="botao secundario mini" type="button" data-aplicar @click="aplicar">Aplicar</button>
        </template>
        <FiltroResponsavel v-model="resp" @update:model-value="filtrar" />
    </div>
    <div class="grade-insp">
        <button v-for="k in CARTOES" :key="k" type="button" class="cartao indicador insp" :class="{ ativo: tipo === k }"
                :data-tipo="k" :aria-pressed="tipo === k" @click="escolherTipo(k)">
            <div class="rotulo-ind">{{ TIPOS[k].nome }}</div><div class="valor">{{ r.resumo[k] ? r.resumo[k].quantidade : 0 }}</div>
            <div class="detalhe">{{ r.resumo[k] ? reais(r.resumo[k].valor) : '—' }}</div></button>
    </div>
    <section class="cartao" style="padding:8px 12px">
        <template v-if="eventos.length">
            <div class="tabela-rolagem alta"><table>
                <thead><tr><th>Quando</th><th>Oportunidade</th><th>O que mudou</th><th class="opcional">Responsável</th><th class="opcional">Feito por</th></tr></thead>
                <tbody><tr v-for="(e, i) in eventos" :key="i">
                    <td class="suave">{{ dataHora(e.quando) }}</td>
                    <td><a :href="'#/oportunidade/' + e.oportunidade.id">{{ e.oportunidade.nome }}</a></td>
                    <td><span class="selo" :class="TIPOS[e.tipo].cor">{{ TIPOS[e.tipo].nome }}</span> {{ TIPOS[e.tipo].texto(e) }}</td>
                    <td class="opcional">{{ e.responsavel?.nome || '—' }}</td>
                    <td class="opcional">{{ e.usuario?.nome || 'Automação' }}</td>
                </tr></tbody></table></div>
            <p v-if="r.cortado" class="suave pequeno" style="margin:8px 12px">Mostrando as 500 mudanças mais recentes. Diminua o período para ver tudo.</p>
        </template>
        <div v-else class="vazio"><strong>Nada mudou{{ tipo ? ' deste tipo' : '' }} no período</strong>As mudanças passam a ser registradas a partir de agora.</div>
    </section>
</template>
