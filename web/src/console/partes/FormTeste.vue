<!-- Estender (ou reabrir) o teste grátis de uma conta (o antigo estender()).
     Abrir com abrirModal(FormTeste, { conta, reabrir }). Devolve true se salvou. -->
<script setup>
import { ref } from 'vue';
import { put } from '../api.js';
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const props = defineProps({ conta: { type: Object, required: true }, reabrir: Boolean });
const { fechar } = useModal();
const dias = ref('14');

async function salvar() {
    await put(`/contas/${props.conta.id}/teste`, { dias: Number(dias.value) });
    aviso(props.reabrir ? 'Teste reaberto.' : 'Teste estendido.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>{{ reabrir ? 'Reabrir' : 'Estender' }} o teste de {{ conta.nome }}</h2>
        <p class="suave">{{ reabrir ? 'A conta volta a funcionar na hora, com tudo o que já foi cadastrado.' : 'O teste passa a terminar na nova data.' }}</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo">
                <label for="t-dias">Teste grátis por mais</label>
                <select id="t-dias" v-model="dias" name="dias">
                    <option value="7">7 dias</option><option value="14">14 dias</option><option value="30">30 dias</option>
                </select>
                <div class="dica">Conta a partir de hoje.</div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ reabrir ? 'Reabrir' : 'Estender' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
