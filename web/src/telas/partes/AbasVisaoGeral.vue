<!-- Abas em pílula da Visão Geral (o antigo abasHtml de telas/visao-geral.js): cada uma é um endereço
     (#/visao-geral/leads ...). Leads some sem prospecção; Metas e Previsão dependem do plano.

         <AbasVisaoGeral aba="previsao" /> -->
<script>
const ABAS = { prioridades: 'Prioridades do dia', oportunidades: 'Oportunidades', leads: 'Leads', atividades: 'Atividades', metas: 'Metas', previsao: 'Previsão' };
const PLANO_DA_ABA = { metas: 'metas', previsao: 'previsao' };

/** { chave: nome } das abas que a empresa vê. `sessao` = useSessao(). */
export function abasVisiveis(sessao) {
    // Leads some quando a empresa desligou a prospecção (Configurações › Personalização).
    return Object.fromEntries(Object.entries(ABAS).filter(([k]) => (k !== 'leads' || sessao.moduloLigado('leads'))
        && (!PLANO_DA_ABA[k] || sessao.temModulo(PLANO_DA_ABA[k]))));
}
</script>

<script setup>
import { inject } from 'vue';
import { useSessao } from '@/lojas/sessao.js';

defineProps({ aba: { type: String, required: true } });
const app = inject('app');
const abas = abasVisiveis(useSessao());
</script>

<template>
    <div class="abas-pilula" role="tablist">
        <button v-for="(nome, k) in abas" :key="k" role="tab" type="button" :data-aba="k" :aria-selected="k === aba" @click="app.ir('visao-geral/' + k)">{{ nome }}</button>
    </div>
</template>
