<!-- Modal "Lançar faturamento" da ficha do cliente: lança ou corrige à mão o valor de um mês.
     abrirModal(FormFaturamento, { organizacaoId, mes }) -> true se salvou | false

     O valor SUBSTITUI o que estiver lançado para o mês (e contrato) escolhido; vazio apaga o lançamento. -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { lerValor } from '@/util/formato.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import { mesDeHoje, mesLongo } from './faturamento-comum.js';

const props = defineProps({
    organizacaoId: { type: Number, required: true },
    /** Mês que já vem escolhido ("2026-07"). */
    mes: { type: String, default: '' },
});
const { fechar } = useModal();
const limite = mesDeHoje();
const f = reactive({ mes: props.mes || limite, valor: '', contratoId: '' });

// Contratos do cliente, para quem quer abrir o valor por contrato (opcional).
const contratos = ref([]);
api.get(`/api/organizacoes/${props.organizacaoId}/contratos`).then(d => { contratos.value = d.itens || []; }).catch(() => { });

async function salvar() {
    if (!/^\d{4}-\d{2}$/.test(f.mes)) throw new Error('Escolha o mês.');
    if (f.mes > limite) throw new Error('O mês do faturamento não pode ser no futuro.');
    const vazio = String(f.valor).trim() === '';
    await api.put(`/api/organizacoes/${props.organizacaoId}/faturamento`,
        { mes: f.mes, valor: vazio ? null : lerValor(f.valor), contratoId: f.contratoId || null });
    aviso(vazio ? `Lançamento de ${mesLongo(f.mes)} apagado.` : `Faturamento de ${mesLongo(f.mes)} salvo.`);
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>Lançar faturamento</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="ft-mes">Mês</label><input id="ft-mes" v-model="f.mes" name="mes" type="month" :max="limite" required></div>
                <div class="campo"><label for="ft-valor">Valor faturado (R$)</label><input id="ft-valor" v-model="f.valor" name="valor" inputmode="decimal" placeholder="ex.: 1.200,50"></div>
            </div>
            <div v-if="contratos.length" class="campo"><label for="ft-contrato">Contrato (opcional)</label>
                <select id="ft-contrato" v-model="f.contratoId" name="contratoId">
                    <option value="">Cliente como um todo (sem contrato)</option>
                    <option v-for="c in contratos" :key="c.id" :value="c.id">{{ c.produto }}{{ c.numero ? ' · nº ' + c.numero : '' }}</option>
                </select></div>
            <small class="suave" style="display:block;margin-bottom:12px">O valor substitui o que já estiver lançado para este mês{{ contratos.length ? ' e contrato' : '' }} (não soma).
                Deixe o valor vazio para apagar o lançamento.</small>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
