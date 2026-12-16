<!-- Suspender uma conta, com o motivo que o cliente vê ao ser desconectado (parte do antigo suspender()).
     Abrir com abrirModal(FormSuspender, { conta }). Devolve true se suspendeu. -->
<script setup>
import { ref } from 'vue';
import { put } from '../api.js';
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const props = defineProps({ conta: { type: Object, required: true } });
const { fechar } = useModal();
const motivo = ref('');

async function salvar() {
    await put(`/contas/${props.conta.id}/suspensao`, { suspender: true, motivo: motivo.value });
    aviso('Conta suspensa.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>Suspender {{ conta.nome }}?</h2>
        <p>Ninguém da empresa consegue entrar e quem estiver usando sai na hora, vendo o motivo. Na tela de login a resposta é a mesma de senha errada; quem acertar a senha recebe o motivo por e-mail. Os dados ficam guardados.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="s-mot">Motivo (o cliente vê ao ser desconectado e por e-mail)</label><input id="s-mot" v-model="motivo" name="motivo" maxlength="200" required placeholder="Ex.: fatura de novembro em aberto"></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao perigo" type="submit" :disabled="enviando">Suspender</button>
            </div>
        </Formulario>
    </Modal>
</template>
