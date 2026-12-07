<!-- Janela modal: fundo escuro + caixa. Esc ou clique fora fecham; ao fechar, o foco volta para onde estava.
     Ao abrir, o foco vai para o primeiro campo (quem quiser outro, foca no próprio onMounted ou com v-foco).

     1) Dentro de um componente aberto por abrirModal (o caso comum):
            <Modal> <h2>Título</h2> ... <button class="botao secundario" type="button" @click="fechar()">Cancelar</button> </Modal>
        Esc/clique fora chamam sozinhos o fechar() do abrirModal, devolvendo `cancelado` (padrão: null).

     2) Direto no template de uma tela:
            <Modal v-if="aberto" @fechar="aberto = false"> ... </Modal>

     Props: largo (caixa de até 1000px, a antiga classe "largo"); cancelado (valor, ou função que devolve o valor,
     entregue a quem chamou abrirModal quando fecha por Esc/clique fora). -->
<script setup>
import { inject, onBeforeUnmount, onMounted, ref } from 'vue';
import { CHAVE_MODAL, pilhaModais as pilha } from '../util/modal-chave.js';

const props = defineProps({
    largo: Boolean,
    cancelado: { default: null },
});
const emit = defineEmits(['fechar']);

const aberto = inject(CHAVE_MODAL, null);
const fundo = ref(null);
const anterior = document.activeElement;

// Vários modais empilhados (ex.: Importar > Ver os campos): Esc fecha só o de cima.
const eu = {};

function cancelar() {
    emit('fechar');
    aberto?.fechar(typeof props.cancelado === 'function' ? props.cancelado() : props.cancelado);
}
function tecla(e) {
    if (e.key === 'Escape' && pilha[pilha.length - 1] === eu) cancelar();
}

onMounted(() => {
    pilha.push(eu);
    aberto?.desenhou();
    document.addEventListener('keydown', tecla);
    fundo.value?.querySelector('input:not([type=hidden]), select, button')?.focus();
});
onBeforeUnmount(() => {
    const i = pilha.indexOf(eu);
    if (i >= 0) pilha.splice(i, 1);
    document.removeEventListener('keydown', tecla);
    anterior?.focus?.();
});
</script>

<template>
    <Teleport to="body">
        <div ref="fundo" class="fundo-modal" @mousedown.self="cancelar">
            <div class="modal" :class="{ largo }" role="dialog" aria-modal="true"><slot /></div>
        </div>
    </Teleport>
</template>
