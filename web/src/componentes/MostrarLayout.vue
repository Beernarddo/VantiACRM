<!-- "Campos da tabela de Leads/Oportunidades": o que uma integração ou planilha precisa preencher
     (o antigo mostrarLayout). Abra com `mostrarLayout('leads' | 'oportunidades' | 'contatos' | 'contratos')` de util/formularios.js. -->
<script setup>
import { useModal } from '../util/modais.js';
import { LAYOUT_INTEGRACAO } from '../util/formato.js';
import Modal from './Modal.vue';

defineProps({ qual: { type: String, required: true } });
const { fechar } = useModal();
</script>

<template>
    <Modal>
        <h2>Campos da tabela de {{ { leads: 'Leads', contatos: 'Contatos', contratos: 'Contratos' }[qual] || 'Oportunidades' }}</h2>
        <p class="suave pequeno">É esta tabela que uma integração com outro CRM (ou uma planilha importada) precisa preencher.</p>
        <div class="tabela-rolagem"><table>
            <thead><tr><th>Campo</th><th>Formato</th><th>Observação</th></tr></thead>
            <tbody><tr v-for="[c, f, o] in LAYOUT_INTEGRACAO[qual]" :key="c"><td><code>{{ c }}</code></td><td class="pequeno">{{ f }}</td><td class="pequeno suave">{{ o }}</td></tr></tbody>
        </table></div>
        <div class="botoes"><button class="botao" type="button" @click="fechar()">Fechar</button></div>
    </Modal>
</template>
