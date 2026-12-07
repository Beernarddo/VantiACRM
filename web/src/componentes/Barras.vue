<!-- Barras horizontais de uma série só (cor única da marca, sem legenda) — o antigo barras().

         <Barras :itens="[{ rotulo: 'Proposta', valor: 12000, texto: 'R$ 12.000', href: '#/oportunidades', dica: '3 negócios' }]" />

     Cada item: { rotulo, valor (número que define o comprimento), texto (rótulo à direita), href?, dica? }.
     Prop vazio: o que mostrar sem dados (padrão "Sem dados no período."). -->
<script setup>
import { computed } from 'vue';

const props = defineProps({
    itens: { type: Array, required: true },
    vazio: { type: String, default: 'Sem dados no período.' },
});
const semDados = computed(() => !props.itens.length || props.itens.every(i => !Number(i.valor)));
const linhas = computed(() => {
    const max = Math.max(...props.itens.map(i => Number(i.valor)), 0);
    return props.itens.map(i => ({
        ...i,
        largura: max ? Math.max(Number(i.valor) ? 1 : 0, Math.round(100 * Number(i.valor) / max)) : 0,
    }));
});
</script>

<template>
    <p v-if="semDados" class="suave">{{ vazio }}</p>
    <div v-else class="barras" role="list">
        <component :is="i.href ? 'a' : 'div'" v-for="(i, n) in linhas" :key="n" class="barra-linha" role="listitem"
                   :href="i.href || null" :title="i.dica || ''">
            <span class="barra-rotulo">{{ i.rotulo }}</span>
            <span class="trilho"><span class="preenchido" :style="{ display: 'block', width: i.largura + '%' }"></span></span>
            <span class="rotulo-barra">{{ i.texto }}</span>
        </component>
    </div>
</template>
