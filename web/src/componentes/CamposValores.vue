<!-- Mensalidade, Instalação e Valor da oportunidade — só os visíveis, com o rótulo da empresa (o antigo
     camposValores). Escreve em form.mensalidade, form.instalacao e form.valor, como texto ("1.500,00").

         const f = reactive({ titulo: '', ...fixosIniciais(op) });        // util/campos-op.js
         <CamposValores pre="f" :form="f" />
         ... corpo = { ..., ...lerFixos(f, op) }                          // lerFixos converte e valida

     Props: pre (prefixo dos ids: "f" -> f-mensalidade...), form (objeto reativo). -->
<script setup>
import { campoOp } from '../util/campos-op.js';
import GradeDe from './GradeDe.vue';

defineProps({
    pre: { type: String, required: true },
    form: { type: Object, required: true },
});
const visiveis = ['mensalidade', 'instalacao', 'valor'].map(k => ({ k, ...campoOp(k) })).filter(c => c.visivel);
</script>

<template>
    <GradeDe :n="visiveis.length">
        <div v-for="c in visiveis" :key="c.k" class="campo"><label :for="pre + '-' + c.k">{{ c.rotulo }} (R$)</label>
            <input :id="pre + '-' + c.k" v-model="form[c.k]" :name="c.k" inputmode="decimal" placeholder="0,00"></div>
    </GradeDe>
</template>
