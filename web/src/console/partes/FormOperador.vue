<!-- Nova pessoa na equipe Vantia (parte do antigo equipe()).
     Abrir com abrirModal(FormOperador). Devolve { nome, email, senhaProvisoria } ou null. -->
<script setup>
import { reactive } from 'vue';
import { post } from '../api.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const { fechar } = useModal();
const f = reactive({ nome: '', email: '' });

async function criar() {
    const r = await post('/operadores', { nome: f.nome, email: f.email });
    fechar({ nome: f.nome, email: r.operador.email, senhaProvisoria: r.senhaProvisoria });
}
</script>

<template>
    <Modal>
        <h2>Nova pessoa na equipe Vantia</h2>
        <Formulario :acao="criar" v-slot="{ enviando }">
            <div class="campo"><label for="o-nome">Nome</label><input id="o-nome" v-model="f.nome" name="nome" maxlength="120" required></div>
            <div class="campo"><label for="o-email">E-mail</label><input id="o-email" v-model="f.email" name="email" type="email" maxlength="160" required></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Criar</button>
            </div>
        </Formulario>
    </Modal>
</template>
