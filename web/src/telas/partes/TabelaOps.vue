<!-- Tabela resumida de oportunidades das fichas de contato e de cliente (o antigo tabelaOps de telas/contato.js).

         <TabelaOps :ops="d.oportunidades" /> -->
<script setup>
import { reais } from '@/util/formato.js';
import Selo from '@/componentes/Selo.vue';

defineProps({ ops: { type: Array, required: true } });
</script>

<template>
    <p v-if="!ops.length" class="suave">Nenhuma oportunidade.</p>
    <div v-else class="tabela-rolagem"><table>
        <thead><tr><th>Oportunidade</th><th>Situação</th><th class="num">Valor</th><th class="opcional">Responsável</th></tr></thead>
        <tbody>
            <tr v-for="o in ops" :key="o.id">
                <td><a class="forte" :href="'#/oportunidade/' + o.id">{{ o.titulo }}</a></td>
                <td><template v-if="o.status === 'ABERTA'">{{ o.etapa.nome }}</template><Selo v-else tipo="status" :valor="o.status" /></td>
                <td class="num">{{ reais(o.valor) }}</td>
                <td class="opcional">{{ o.responsavel.nome }}</td>
            </tr>
        </tbody>
    </table></div>
</template>
