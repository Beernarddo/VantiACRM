<!-- Campos personalizados preenchidos, como linhas <dt>/<dd> de uma ficha (o antigo mostrarCampos).
     Vai dentro de um <dl class="dados">:

         <dl class="dados"> ... <MostrarCampos :defs="defs" :valores="o.extras" /> ... </dl> -->
<script setup>
import { computed } from 'vue';
import { valorCampo } from '../util/formato.js';

const props = defineProps({
    defs: { type: Array, default: () => [] },
    valores: { type: Object, default: null },
});
const linhas = computed(() => (props.defs || [])
    .map(c => ({ id: c.id, nome: c.nome, valor: valorCampo(c, props.valores?.[c.id]) }))
    .filter(l => l.valor != null));
</script>

<template>
    <div v-for="l in linhas" :key="l.id"><dt>{{ l.nome }}</dt><dd>{{ l.valor }}</dd></div>
</template>
