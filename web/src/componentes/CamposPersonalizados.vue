<!-- Campos personalizados dentro de um formulário (os antigos htmlCampos + lerCampos).

         const defs = await camposDe('OPORTUNIDADE');     // util/dados.js
         const extras = ref();                            // o componente preenche; é o que vai no corpo da API
         <CamposPersonalizados :defs="defs" :valores="op?.extras" v-model="extras" />
         ... await api.post('/api/oportunidades', { ..., extras: extras.value });

     O v-model sai pronto para enviar: { [idDoCampo]: valor } (SIM_NAO vira true/false/''; os outros, o texto
     digitado) — ou undefined quando a empresa não tem campos personalizados. `valores` é só o ponto de partida. -->
<script setup>
import { reactive, watch } from 'vue';

const props = defineProps({
    /** Definições vindas de camposDe(): [{ id, nome, tipo, obrigatorio, opcoes }]. */
    defs: { type: Array, default: () => [] },
    /** Valores já salvos (ex.: op.extras): { [id]: valor }. */
    valores: { type: Object, default: null },
    modelValue: { type: Object, default: undefined },
});
const emit = defineEmits(['update:modelValue']);

// O que está nos campos, sempre como texto (igual ao que o <form> antigo guardava).
const texto = reactive({});
for (const c of props.defs || []) {
    const v = props.valores?.[c.id] ?? '';
    if (c.tipo === 'LISTA') texto[c.id] = (c.opcoes || []).includes(v) ? v : '';
    else if (c.tipo === 'SIM_NAO') texto[c.id] = v === true ? 'true' : v === false ? 'false' : '';
    else if (c.tipo === 'NUMERO') texto[c.id] = v === '' ? '' : Number(v).toLocaleString('pt-BR');
    else texto[c.id] = String(v);
}

function paraEnviar() {
    if (!props.defs || !props.defs.length) return undefined;
    const out = {};
    for (const c of props.defs) {
        const v = texto[c.id];
        out[c.id] = c.tipo === 'SIM_NAO' ? (v === '' ? '' : v === 'true') : v;
    }
    return out;
}
watch(texto, () => emit('update:modelValue', paraEnviar()), { immediate: true });
</script>

<template>
    <div v-if="defs && defs.length" class="grade-2 compacta campos-extras">
        <div v-for="c in defs" :key="c.id" class="campo">
            <label :for="'x-' + c.id">{{ c.nome }}{{ c.obrigatorio ? ' *' : '' }}</label>
            <select v-if="c.tipo === 'LISTA'" :id="'x-' + c.id" v-model="texto[c.id]" :name="'x_' + c.id">
                <option value="">—</option>
                <option v-for="o in c.opcoes" :key="o" :value="o">{{ o }}</option>
            </select>
            <select v-else-if="c.tipo === 'SIM_NAO'" :id="'x-' + c.id" v-model="texto[c.id]" :name="'x_' + c.id">
                <option value="">—</option>
                <option value="true">Sim</option>
                <option value="false">Não</option>
            </select>
            <input v-else-if="c.tipo === 'DATA'" :id="'x-' + c.id" v-model="texto[c.id]" :name="'x_' + c.id" type="date">
            <input v-else-if="c.tipo === 'NUMERO'" :id="'x-' + c.id" v-model="texto[c.id]" :name="'x_' + c.id" inputmode="decimal">
            <input v-else :id="'x-' + c.id" v-model="texto[c.id]" :name="'x_' + c.id" maxlength="500">
        </div>
    </div>
</template>
