<!-- Módulos como selos (o antigo chips()): <Chips :chaves="plano.modulos" />. Lista vazia = "só a base". -->
<script setup>
import { nomeModulo } from '../estado.js';

defineProps({ chaves: { type: Array, default: () => [] } });
</script>

<template>
    <template v-if="chaves.length">
        <template v-for="k in chaves" :key="k"><span class="selo">{{ nomeModulo(k) }}</span>{{ ' ' }}</template>
    </template>
    <span v-else class="suave pequeno">só a base</span>
</template>
