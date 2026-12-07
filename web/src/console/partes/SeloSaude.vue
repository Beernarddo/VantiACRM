<!-- Selo do nível de saúde da conta (o antigo seloSaude()): <SeloSaude :saude="c.saude" />. -->
<script setup>
import { computed } from 'vue';

const props = defineProps({ saude: { type: Object, required: true } });

const NIVEL = {
    BOA: ['verde', 'Saudável'], ATENCAO: ['ambar', 'Atenção'], RISCO: ['vermelho', 'Em risco'], SUSPENSA: ['cinza', 'Suspensa'],
};
const par = computed(() => NIVEL[props.saude.nivel] || ['cinza', props.saude.nivel]);
</script>

<template>
    <span class="selo" :class="par[0]">{{ par[1] }}</span>
</template>
