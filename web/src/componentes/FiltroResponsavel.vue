<!-- Filtro de responsável no topo das listas (o antigo filtroResponsavel). Só aparece para gestor/admin.

         const resp = ref(null);                       // id (texto) ou null = toda a equipe
         <FiltroResponsavel v-model="resp" @update:model-value="recarregar" />

     O valor sai como texto (o id, igual ao antigo) ou null. -->
<script setup>
import { ref } from 'vue';
import { useSessao } from '../lojas/sessao.js';
import { equipe } from '../util/dados.js';
import { aviso } from '../util/aviso.js';

defineProps({ modelValue: { type: [String, Number], default: null } });
defineEmits(['update:modelValue']);

const sessao = useSessao();
const lista = ref([]);
if (sessao.gerencia) equipe().then(l => { lista.value = l; }).catch(e => aviso(e.message, 'erro'));
</script>

<template>
    <label v-if="sessao.gerencia" class="filtro-inline"><span class="suave pequeno">Responsável</span>
        <select data-filtro-resp @change="$emit('update:modelValue', $event.target.value || null)">
            <option value="" :selected="modelValue == null || modelValue === ''">Toda a equipe</option>
            <option v-for="u in lista" :key="u.id" :value="String(u.id)" :selected="String(u.id) === String(modelValue ?? '')">{{ u.nome }}</option>
        </select>
    </label>
</template>
