<!-- Raiz do Console Vantia (de console/console.js): decide entre o login e a casca com as telas.
     Sem token: tela de entrar. Com token: carrega o operador e os módulos e mostra a casca. -->
<script setup>
import { onMounted, onUnmounted, ref } from 'vue';
import { get, guardar, quandoPerderSessao, token } from './api.js';
import { estado } from './estado.js';
import { aviso } from '../util/aviso.js';
import Casca from './Casca.vue';
import Entrar from './telas/Entrar.vue';

const logado = ref(!!token());
/** A casca só aparece depois que o operador e os módulos chegaram. */
const pronto = ref(false);
const endereco = ref(location.hash);
/** Trocar este número desenha de novo a tela de entrar (formulário limpo). */
const vezLogin = ref(0);

function mostrarLogin() {
    logado.value = false;
    pronto.value = false;
    vezLogin.value++;
}
// O servidor recusou a sessão (venceu, ou o acesso foi desativado): o token já foi apagado; volta ao login.
quandoPerderSessao(mostrarLogin);

async function iniciar() {
    // Com senha provisória o servidor só responde "quem sou eu" e a troca de senha: o resto (inclusive os
    // módulos) só carrega depois de trocar, e até lá a única tela é Minha conta.
    try {
        estado.eu = await get('/eu');
        estado.modulos = estado.eu.trocarSenha ? [] : await get('/modulos');
    } catch { return; }
    pronto.value = true;
    if (estado.eu.trocarSenha) { location.hash = '#/conta'; aviso('Crie uma senha sua antes de continuar.'); }
    endereco.value = location.hash;
}

/** Login completo (senha e código): guarda o token e entra. */
function entrou(sessao) {
    guardar(sessao.token);
    logado.value = true;
    iniciar();
}

function sair() {
    guardar(null);
    location.hash = '';
    mostrarLogin();
}

function aoMudarEndereco() {
    if (!token()) { if (logado.value) mostrarLogin(); return; }
    if (!pronto.value) { logado.value = true; iniciar(); return; }
    // Senha provisória: qualquer endereço volta para Minha conta (o servidor recusaria as outras telas).
    if (estado.eu?.trocarSenha && location.hash !== '#/conta') { location.hash = '#/conta'; return; }
    endereco.value = location.hash;
    estado.vez++;   // cada mudança de endereço abre a tela de novo, como no Console antigo
}

onMounted(() => window.addEventListener('hashchange', aoMudarEndereco));
onUnmounted(() => window.removeEventListener('hashchange', aoMudarEndereco));

if (logado.value) iniciar();
</script>

<template>
    <Entrar v-if="!logado" :key="vezLogin" @entrou="entrou" />
    <Casca v-else-if="pronto" :endereco="endereco" @sair="sair" />
</template>
