<!-- Barra dos passos da implantação (o antigo progresso()): <Progresso :feitos="2" :total="5" />. -->
<script setup>
defineProps({ feitos: { type: Number, default: 0 }, total: { type: Number, default: 0 } });
</script>

<template>
    <div class="progresso" role="img" :aria-label="`${feitos} de ${total} passos`">
        <span :style="{ width: (total ? Math.round(feitos * 100 / total) : 0) + '%' }"></span>
    </div><span class="pequeno suave">{{ feitos }} de {{ total }} passos</span>
</template>
