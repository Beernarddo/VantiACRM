<!-- Modal "Vincular a contato" de uma conversa de WhatsApp/e-mail (o antigo vincular de telas/conversas.js).

         if (await abrirModal(FormVincular, { canal, numero })) ...reler a conversa e a lista

     Devolve true se vinculou; null se cancelou. -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import CampoBusca from '@/componentes/CampoBusca.vue';
import { fone } from './conversas-comum.js';

const props = defineProps({
    canal: { type: String, required: true },
    numero: { type: String, required: true },
});
const { fechar } = useModal();
const contato = ref(null);

async function vincular() {
    if (!contato.value) throw new Error('Escolha o contato na lista.');
    await api.post('/api/mensagens/vincular', { canal: props.canal, numero: props.numero, contatoId: Number(contato.value.id) });
    fechar(true);
    aviso('Conversa vinculada.');
}
</script>

<template>
    <Modal>
        <h2>Vincular {{ fone(numero) }} a um contato</h2>
        <p class="suave pequeno">As mensagens deste número passam a aparecer no contato e o próximo recebimento já chega com o nome dele.</p>
        <Formulario :acao="vincular" v-slot="{ enviando }">
            <CampoBusca v-model="contato" nome="contatoId" tipo="contatos" rotulo="Contato" />
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Vincular</button>
            </div>
        </Formulario>
    </Modal>
</template>
