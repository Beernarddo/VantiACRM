<!-- Vários campos lado a lado: a grade se ajusta a quantos sobraram visíveis (o antigo gradeDe).
     Com n > 1 embrulha em <div class="grade-N compacta"> (N até 3); com 1 ou 0, não põe nada em volta.

         <GradeDe :n="visiveis.length"> <div class="campo">...</div> <div class="campo">...</div> </GradeDe> -->
<script setup>
defineProps({ n: { type: Number, required: true } });
</script>

<template>
    <div v-if="n > 1" :class="`grade-${Math.min(n, 3)} compacta`"><slot /></div>
    <slot v-else />
</template>
