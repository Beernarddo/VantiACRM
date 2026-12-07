<!-- <select> de responsável num formulário (o antigo campoResponsavel). Só aparece para gestor/admin; para o
     vendedor não desenha nada e o v-model fica como está (null = o servidor usa o próprio vendedor).

         const responsavelId = ref(op?.responsavel?.id ?? null);
         <CampoResponsavel v-model="responsavelId" />
         ... responsavelId: responsavelId.value

     Para gestor/admin, v-model vazio (null) vira o próprio usuário logado — a não ser com `rodizio`, que
     acrescenta a opção "Rodízio automático" (valor null) e a deixa escolhida.
     Com `fila` (leads), acrescenta a opção "Sem responsável" (valor 0): quem usa manda `responsavelId: null`
     de propósito e o lead fica na fila que a gestão distribui.
     Props: rotulo (padrão "Responsável"), rodizio, fila, id (padrão "f-resp"; mude se houver dois na mesma tela). -->
<script setup>
import { computed, ref } from 'vue';
import { useSessao } from '../lojas/sessao.js';
import { equipe } from '../util/dados.js';
import { aviso } from '../util/aviso.js';

const props = defineProps({
    modelValue: { type: [Number, String], default: null },
    rotulo: { type: String, default: 'Responsável' },
    rodizio: Boolean,
    fila: Boolean,
    id: { type: String, default: 'f-resp' },
});
const emit = defineEmits(['update:modelValue']);

const sessao = useSessao();
const lista = ref([]);

if (sessao.gerencia) {
    if (props.modelValue == null && !props.rodizio) emit('update:modelValue', sessao.usuario.id);
    equipe().then(l => { lista.value = l; }).catch(e => aviso(e.message, 'erro'));
}

const valor = computed({
    get: () => props.modelValue ?? '',
    set: v => emit('update:modelValue', v === '' ? null : Number(v)),
});
</script>

<template>
    <div v-if="sessao.gerencia" class="campo">
        <label :for="id">{{ rotulo }}</label>
        <select :id="id" v-model="valor" name="responsavelId">
            <option v-if="rodizio" value="">Rodízio automático (Configurações › Distribuição de leads)</option>
            <option v-if="fila" :value="0">Sem responsável (fila para distribuir)</option>
            <option v-for="u in lista" :key="u.id" :value="u.id">{{ u.nome }}</option>
        </select>
    </div>
</template>
