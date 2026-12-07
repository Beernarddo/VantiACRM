<!-- Produto e Tipo da oportunidade — só os que a empresa deixou visíveis, com o rótulo dela
     (os antigos camposProdutoTipo + gradeDe). Escreve em form.produto e form.tipo.

         const f = reactive({ titulo: '', ...fixosIniciais(op) });        // util/campos-op.js
         <CamposProdutoTipo pre="f" :form="f" :produtos="produtos" />
         ... corpo = { ..., ...lerFixos(f, op) }

     Com mais de um campo visível, eles ficam lado a lado numa grade (grade-2/grade-3 compacta). Para pôr outro
     campo na mesma grade, use os slots #antes ou #depois (um único <div class="campo"> em cada):

         <CamposProdutoTipo pre="co" :form="f" :produtos="produtos">
             <template #depois><div class="campo"><label for="co-etapa">Etapa</label>...</div></template>
         </CamposProdutoTipo>

     Props: pre (prefixo dos ids: "f" -> f-produto, f-tipo), form (objeto reativo), produtos (sugestões),
     semProduto (não desenha o Produto, como no "Gerar oportunidade" do lead). -->
<script setup>
import { useSlots } from 'vue';
import { campoOp, tiposOp } from '../util/campos-op.js';
import GradeDe from './GradeDe.vue';

const props = defineProps({
    pre: { type: String, required: true },
    form: { type: Object, required: true },
    produtos: { type: Array, default: () => [] },
    semProduto: Boolean,
});
const slots = useSlots();

const p = campoOp('produto'), t = campoOp('tipo');
const mostraProduto = p.visivel && !props.semProduto;
// Um tipo antigo que saiu da lista da empresa continua aparecendo, para não se perder ao salvar.
const tipo0 = props.form.tipo;
const tipos = tiposOp();
const opcoes = tipo0 && !tipos.includes(tipo0) ? [tipo0, ...tipos] : tipos;
const quantos = (slots.antes ? 1 : 0) + (mostraProduto ? 1 : 0) + (t.visivel ? 1 : 0) + (slots.depois ? 1 : 0);
</script>

<template>
    <GradeDe :n="quantos">
        <slot name="antes" />
        <div v-if="mostraProduto" class="campo"><label :for="pre + '-produto'">{{ p.rotulo }}</label>
            <input :id="pre + '-produto'" v-model="form.produto" name="produto" maxlength="120" :list="pre + '-produtos'">
            <datalist :id="pre + '-produtos'"><option v-for="x in produtos" :key="x" :value="x" /></datalist></div>
        <div v-if="t.visivel" class="campo"><label :for="pre + '-tipo'">{{ t.rotulo }}</label>
            <select :id="pre + '-tipo'" v-model="form.tipo" name="tipo"><option value="">—</option>
                <option v-for="x in opcoes" :key="x" :value="x">{{ x }}</option></select></div>
        <slot name="depois" />
    </GradeDe>
</template>
