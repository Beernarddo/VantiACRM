<!-- Abas do topo dos Relatórios (o antigo abasRelatorio de telas/relatorios.js): Vendas por vendedor e,
     se o plano tem o módulo de previsão, Inspeção do pipeline.

         <AbasRelatorio aba="vendas" />      aba: 'vendas' | 'faturamento' | 'inspecao' -->
<script setup>
import { inject } from 'vue';
import { useSessao } from '@/lojas/sessao.js';

defineProps({ aba: { type: String, required: true } });
const app = inject('app');
const sessao = useSessao();
</script>

<template>
    <div class="abas" role="tablist">
        <button role="tab" type="button" :aria-selected="aba === 'vendas'" data-rel="" @click="app.ir('relatorios')">Vendas por vendedor</button>
        <button v-if="sessao.temModulo('relacionamento')" role="tab" type="button" :aria-selected="aba === 'faturamento'" data-rel="faturamento" @click="app.ir('relatorios/faturamento')">Faturamento</button>
        <button v-if="sessao.temModulo('previsao')" role="tab" type="button" :aria-selected="aba === 'inspecao'" data-rel="inspecao"
                @click="app.ir('relatorios/inspecao')">Inspeção do pipeline</button>
        <button v-if="sessao.temModulo('bi')" role="tab" type="button" :aria-selected="aba === 'bi'" data-rel="bi" @click="app.ir('bi')">BI</button>
    </div>
</template>
