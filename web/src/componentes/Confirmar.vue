<!-- Confirmação simples. Não use direto: chame `confirmar(titulo, texto, botao, perigo)` de util/modais.js. -->
<script setup>
import { useModal } from '../util/modais.js';
import Modal from './Modal.vue';

defineProps({
    titulo: String,
    texto: String,
    botao: { type: String, default: 'Confirmar' },
    perigo: Boolean,
});
const { fechar } = useModal();
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ titulo }}</h2><p>{{ texto }}</p>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
            <button class="botao" :class="{ perigo }" type="button" @click="fechar(true)">{{ botao }}</button>
        </div>
    </Modal>
</template>
