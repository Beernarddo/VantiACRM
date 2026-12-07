<!-- Modal "Gerar chave de API" da tela de Integrações (de telas/integracoes.js).
     abrirModal(FormChaveApi) -> resposta de POST /api/chaves ({ segredo, ... }) | null -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const { fechar } = useModal();
const nome = ref('');

async function gerar() {
    fechar(await api.post('/api/chaves', { nome: nome.value }));
}
</script>

<template>
    <Modal>
        <h2>Gerar chave de API</h2>
        <Formulario :acao="gerar" v-slot="{ enviando }">
            <div class="campo"><label for="ch-nome">Nome</label><input id="ch-nome" v-model="nome" name="nome" maxlength="80" required placeholder="Ex.: RD Station, Pipedrive, Planilha automática">
                <div class="dica">Para você saber depois qual sistema usa esta chave.</div></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Gerar</button>
            </div>
        </Formulario>
    </Modal>
</template>
