<!-- Barra de "% da meta" do ranking de Metas (a antiga `barra(pct)` de telas/metas.js). Sem elemento em volta:
     ponha dentro de <div class="meta-linha">.   <BarraMeta :pct="l.pctValor" />   (pct null = "sem meta") -->
<script setup>
defineProps({ pct: { type: Number, default: null } });
</script>

<template>
    <span v-if="pct == null" class="suave pequeno">sem meta</span>
    <template v-else>
        <div class="meta-barra" :class="pct >= 100 ? 'ok' : pct >= 70 ? 'aviso' : 'baixo'" role="img" :aria-label="pct + '% da meta'"><span :style="{ width: Math.min(pct, 100) + '%' }"></span></div>
        <strong class="pequeno">{{ pct }}%</strong>
    </template>
</template>
