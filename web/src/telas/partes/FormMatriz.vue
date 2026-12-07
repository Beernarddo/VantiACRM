<!-- Ficha do cliente: escolhe (ou tira) a matriz desta empresa, buscando pelo nome (o antigo formMatriz de
     telas/organizacao.js). Abra com abrirModal(FormMatriz, { org, atual }); devolve true se mudou, senão false. -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import CampoBusca from '@/componentes/CampoBusca.vue';

const props = defineProps({
    /** O cliente da ficha: { id, nome }. */
    org: { type: Object, required: true },
    /** A matriz de hoje ({ id, nome }) ou null. */
    atual: { type: Object, default: null },
});
const { fechar } = useModal();
const matriz = ref(props.atual ? { id: props.atual.id, nome: props.atual.nome } : null);

async function tirar() {
    try { await api.put(`/api/organizacoes/${props.org.id}/matriz`, { matrizId: null }); fechar(true); aviso('Matriz removida.'); }
    catch (e) { aviso(e.message, 'erro'); }
}
async function salvar() {
    if (!matriz.value?.id) throw new Error('Busque e escolha a matriz.');
    await api.put(`/api/organizacoes/${props.org.id}/matriz`, { matrizId: Number(matriz.value.id) });
    fechar(true);
    aviso('Matriz definida.');
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>Matriz de {{ org.nome }}</h2>
        <p class="suave">A ficha da matriz mostra as filiais e os totais do grupo.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <CampoBusca v-model="matriz" nome="matrizId" tipo="organizacoes" rotulo="Empresa-mãe (matriz)" />
            <div class="botoes">
                <button v-if="atual" class="botao secundario" type="button" @click="tirar">Não é filial</button>
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
