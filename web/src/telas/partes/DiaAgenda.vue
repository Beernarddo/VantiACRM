<!-- Agenda: o que há num dia do calendário (o antigo abrirDia de telas/agenda.js). Aberto com abrirModal;
     devolve 'mudou' (uma atividade foi concluída/editada), 'marcar' (clicou em "Marcar compromisso") ou null. -->
<script setup>
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import ItemAtividade from '@/componentes/ItemAtividade.vue';

const props = defineProps({
    /** "2026-12-25" */
    dia: { type: String, required: true },
    /** { nome, tipo } ou null */
    feriado: { type: Object, default: null },
    lista: { type: Array, default: () => [] },
});
const { fechar } = useModal();
const [a, m, d] = props.dia.split('-');
</script>

<template>
    <Modal>
        <h2>{{ d }}/{{ m }}/{{ a }}</h2>
        <p v-if="feriado" class="suave">{{ feriado.nome }} · feriado {{ feriado.tipo.toLowerCase() }}</p>
        <ul v-if="lista.length" class="atividades">
            <ItemAtividade v-for="x in lista" :key="x.id" :a="x" mostrar-vinculo @mudou="fechar('mudou')" />
        </ul>
        <p v-else class="suave">Nada marcado neste dia.</p>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="fechar()">Fechar</button>
            <button class="botao" type="button" @click="fechar('marcar')">Marcar compromisso</button>
        </div>
    </Modal>
</template>
