<!-- Situação comercial da conta (o antigo situacao()): suspensa, em teste até a data, ou pagante. -->
<script setup>
import { dia } from '../estado.js';

defineProps({ conta: { type: Object, required: true } });
</script>

<template>
    <span v-if="!conta.ativa" class="selo vermelho">Suspensa</span>
    <span v-else-if="conta.testeAte" class="selo azul">Teste até {{ dia(conta.testeAte) }}</span>
    <span v-else class="selo verde">Pagante</span>
</template>
