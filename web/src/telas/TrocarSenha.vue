<!-- Primeiro acesso com senha provisória (criada pelo administrador): a pessoa cria a própria senha
     (#/trocar-senha, sem a casca). (de telas/trocar-senha.js) -->
<script setup>
import { inject, reactive } from 'vue';
import { api, sessao as tokens } from '../api.js';
import { useSessao } from '../lojas/sessao.js';
import { aviso } from '../util/aviso.js';
import { primeiroNome } from '../util/formato.js';
import { vFoco } from '../util/foco.js';
import MolduraPublica from '../componentes/MolduraPublica.vue';
import Formulario from '../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

// Guardado na abertura: ao sair, a sessão some antes de a tela sair da frente.
const nome = primeiroNome(sessao.usuario.nome);
const f = reactive({ atual: '', nova: '', confirma: '' });

async function salvar() {
    if (f.nova !== f.confirma) throw new Error('As duas senhas novas não são iguais.');
    // A sessão da senha provisória é encerrada; o servidor devolve o token da sessão nova.
    const r = await api.put('/api/eu/senha', { atual: f.atual, nova: f.nova });
    if (r?.token) tokens.salvar(r.token);
    await app.recarregarEu(false);
    aviso('Senha criada. Tudo pronto.');
    app.ir('visao-geral');
}
</script>

<template>
    <MolduraPublica>
        <h1>Olá, {{ nome }}</h1>
        <p class="suave">Você entrou com uma senha provisória. Crie a sua para continuar.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo">
                <label for="atual">Senha provisória</label>
                <input id="atual" v-model="f.atual" v-foco name="atual" type="password" autocomplete="current-password" required>
            </div>
            <div class="campo">
                <label for="nova">Nova senha</label>
                <input id="nova" v-model="f.nova" name="nova" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div>
            </div>
            <div class="campo">
                <label for="confirma">Repita a nova senha</label>
                <input id="confirma" v-model="f.confirma" name="confirma" type="password" autocomplete="new-password" required>
            </div>
            <button class="botao largo" type="submit" :disabled="enviando">Salvar e entrar</button>
        </Formulario>
        <p class="rodape"><button class="link" type="button" @click="app.sair()">Sair</button></p>
    </MolduraPublica>
</template>
