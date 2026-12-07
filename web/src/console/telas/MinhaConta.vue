<!-- Minha conta (#/conta): dados do operador logado e a troca de senha (obrigatória com senha provisória). -->
<script setup>
import { reactive } from 'vue';
import { get, put } from '../api.js';
import { estado } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import Formulario from '../../componentes/Formulario.vue';

estado.eu = await get('/eu');
const f = reactive({ atual: '', nova: '' });

async function trocar() {
    await put('/eu/senha', { atual: f.atual, nova: f.nova });
    f.atual = f.nova = '';
    aviso('Senha trocada.');
    estado.eu = await get('/eu');
}
</script>

<template>
    <p class="suave">{{ estado.eu.email }} · Equipe Vantia{{ estado.eu.doisFatores ? ' · verificação em duas etapas ligada' : '' }}</p>
    <div class="cartao" style="max-width:520px">
        <h2>Trocar senha</h2>
        <p v-if="estado.eu.trocarSenha" class="pequeno aviso-exige">Você está com uma senha provisória: crie a sua.</p>
        <Formulario :acao="trocar" v-slot="{ enviando }">
            <div class="campo"><label for="c-atual">Senha atual</label><input id="c-atual" v-model="f.atual" name="atual" type="password" autocomplete="current-password" required></div>
            <div class="campo">
                <label for="c-nova">Nova senha</label><input id="c-nova" v-model="f.nova" name="nova" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div>
            </div>
            <button class="botao" type="submit" :disabled="enviando">Trocar senha</button>
        </Formulario>
    </div>
</template>
