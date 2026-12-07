<!-- Lista de atividades das fichas (oportunidade, contato, cliente) — os antigos listaAtividades + ligarAtividades.

         <ListaAtividades :atividades="pendentes" vazio="Nenhuma pendência. Agende o próximo passo." @mudou="recarregar" />

     Sem atividades, mostra o texto de `vazio`. @mudou: algo foi concluído/reaberto/editado — recarregue os dados. -->
<script setup>
import ItemAtividade from './ItemAtividade.vue';

defineProps({
    atividades: { type: Array, required: true },
    vazio: { type: String, default: 'Nenhuma atividade.' },
    mostrarVinculo: Boolean,
});
defineEmits(['mudou']);
</script>

<template>
    <p v-if="!atividades.length" class="suave">{{ vazio }}</p>
    <ul v-else class="atividades">
        <ItemAtividade v-for="a in atividades" :key="a.id" :a="a" :mostrar-vinculo="mostrarVinculo" @mudou="$emit('mudou')" />
    </ul>
</template>
