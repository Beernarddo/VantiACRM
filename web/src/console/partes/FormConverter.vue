<!-- "Virou cliente" (o antigo converter()): a conta sai do teste grátis e passa a contar na receita.
     Abrir com abrirModal(FormConverter, { conta }). Devolve true se salvou. -->
<script setup>
import { ref } from 'vue';
import { post } from '../api.js';
import { numero, reais, valorCampo } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const props = defineProps({ conta: { type: Object, required: true } });
const { fechar } = useModal();
const valorCombinado = ref(valorCampo(props.conta.valorCombinado));

async function salvar() {
    const valor = numero(valorCombinado.value);
    if (Number.isNaN(valor)) throw new Error('Valor inválido. Ex.: 450 ou 450,00');
    await post(`/contas/${props.conta.id}/converter`, { valorCombinado: valor });
    aviso('Pronto: ' + props.conta.nome + ' agora é cliente pagante.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>{{ conta.nome }} virou cliente</h2>
        <p class="suave">Sai do teste grátis e passa a contar na receita. Plano atual: <strong>{{ conta.plano || 'sem plano' }}</strong>
            (tabela {{ reais(conta.valorTabela) }}/mês). Para mudar o plano, use "Editar plano e valor".</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo">
                <label for="v-valor">Valor combinado por mês (R$)</label>
                <input id="v-valor" v-model="valorCombinado" name="valorCombinado" inputmode="decimal" placeholder="preço de tabela">
                <div class="dica">Deixe vazio para usar o preço de tabela.</div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Confirmar</button>
            </div>
        </Formulario>
    </Modal>
</template>
