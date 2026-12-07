<!-- Uma atividade numa lista: <li class="atividade"> com o "concluir" e o "Editar" já ligados
     (os antigos itemAtividade + ligarAtividades). Vai dentro de <ul class="atividades">.

         <ul class="atividades">
             <ItemAtividade v-for="a in lista" :key="a.id" :a="a" mostrar-vinculo @mudou="recarregar" />
         </ul>

     @mudou: a atividade foi concluída/reaberta ou editada — a tela deve buscar os dados de novo. -->
<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { abrirModal } from '../util/modais.js';
import { TIPO_ATIVIDADE, quando } from '../util/formato.js';
import FormAtividade from './FormAtividade.vue';

const props = defineProps({
    a: { type: Object, required: true },
    /** Mostra o link da oportunidade / contato / cliente a que a atividade pertence. */
    mostrarVinculo: Boolean,
});
const emit = defineEmits(['mudou']);

/** Nota ou ligação com resultado: é um registro do que aconteceu, não tem o que concluir. */
const registro = computed(() => props.a.tipo === 'NOTA' || (props.a.tipo === 'LIGACAO' && !!props.a.resultadoLigacao));
const marcada = ref(!!props.a.concluida);
const ocupado = ref(false);
watch(() => props.a.concluida, v => { marcada.value = !!v; });

async function concluir(ev) {
    const concluida = ev.target.checked;
    marcada.value = concluida;
    ocupado.value = true;
    try {
        await api.post(`/api/atividades/${props.a.id}/concluir`, { concluida });
        aviso(concluida ? 'Atividade concluída.' : 'Atividade reaberta.');
        emit('mudou');
    } catch (e) {
        aviso(e.message, 'erro');
        marcada.value = !concluida;
        ev.target.checked = !concluida;
    } finally {
        ocupado.value = false;
    }
}

async function editar() {
    if (await abrirModal(FormAtividade, { atividade: props.a })) emit('mudou');
}
</script>

<template>
    <li class="atividade" :class="{ feita: a.concluida, registro }" :data-atividade="a.id">
        <span v-if="registro" class="marcador" aria-hidden="true"></span>
        <input v-else type="checkbox" class="check" :checked="marcada" :disabled="ocupado" :aria-label="'Concluir ' + a.titulo" @change="concluir">
        <div class="corpo">
            <div><span class="tipo-tag">{{ TIPO_ATIVIDADE[a.tipo] }}</span> <strong>{{ a.titulo }}</strong></div>
            <div v-if="a.descricao" class="descricao">{{ a.descricao }}</div>
            <div class="meta">
                <span v-if="registro">{{ quando(a.concluidaEm || a.criadoEm) }}</span>
                <span v-else-if="a.concluida">Feita {{ quando(a.concluidaEm) }}</span>
                <span v-else :class="{ atrasada: a.atrasada }">{{ a.atrasada ? 'Atrasada · ' : '' }}{{ quando(a.prazo) }}</span>
                <span v-if="a.duracaoMin">{{ a.duracaoMin }} min</span>
                <span>{{ a.responsavel.nome }}</span>
                <template v-if="mostrarVinculo">
                    <a v-if="a.oportunidade" :href="'#/oportunidade/' + a.oportunidade.id">{{ a.oportunidade.nome }}</a>
                    <a v-else-if="a.contato" :href="'#/contato/' + a.contato.id">{{ a.contato.nome }}</a>
                    <a v-else-if="a.organizacao" :href="'#/organizacao/' + a.organizacao.id">{{ a.organizacao.nome }}</a>
                </template>
            </div>
        </div>
        <button class="botao secundario mini" type="button" @click="editar">Editar</button>
    </li>
</template>
