<!-- Título de coluna que ordena a tabela ao clicar (o antigo `th()` de telas/relatorios.js).

         <ThOrdenar k="valorGanho" nome="Valor ganho" :ordem="pref.ordem" classe="num" @ordenar="col => ..." />

     ordem: { col, dir: 'asc' | 'desc' } em uso na tabela. -->
<script setup>
defineProps({
    k: { type: String, required: true },
    nome: { type: String, required: true },
    ordem: { type: Object, required: true },
    classe: { type: String, default: '' },
});
defineEmits(['ordenar']);
</script>

<template>
    <th :class="classe" :aria-sort="ordem.col === k ? (ordem.dir === 'asc' ? 'ascending' : 'descending') : 'none'">
        <button type="button" class="ordenar" :data-ordem="k" :title="'Ordenar por ' + nome" @click="$emit('ordenar', k)">{{ nome }}<span aria-hidden="true">{{ ordem.col === k ? (ordem.dir === 'asc' ? ' ▲' : ' ▼') : '' }}</span></button>
    </th>
</template>
