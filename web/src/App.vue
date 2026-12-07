<!-- Raiz do app: decide entre a casca (menu + topo) e as telas soltas (login, trocar senha). -->
<script setup>
import { computed, onErrorCaptured, provide, ref, watch } from 'vue';
import { isNavigationFailure, NavigationFailureType, useRoute } from 'vue-router';
import { quandoPerderSessao } from './api.js';
import { useSessao } from './lojas/sessao.js';
import { ir, roteador, INICIAL } from './rotas.js';
import { aviso, limparAvisos } from './util/aviso.js';
import { conectar, desconectar } from './tempo-real.js';
import Casca from './Casca.vue';
import AvisoInstalar from './componentes/AvisoInstalar.vue';

const sessao = useSessao();
const rota = useRoute();

// Trocar este número remonta a tela atual (o mesmo que "abrir de novo").
const vez = ref(0);
const erroTela = ref(null);
const comCasca = computed(() => !!sessao.eu && !!rota.meta?.rota && !rota.meta.publica && !rota.meta.semCasca);

function sair(motivo) {
    sessao.sair();
    desconectar();
    limparAvisos();
    if (motivo) aviso(motivo, 'erro');
    ir('entrar');
}
quandoPerderSessao(motivo => sair(motivo || 'Sua sessão terminou. Entre de novo.'));

/** O que as telas usam para navegar e mexer na sessão: `const app = inject('app')`. */
provide('app', {
    ir,
    sair,
    /** Depois de login/cadastro: guarda o token e entra. */
    async entrou(sessaoNova) {
        await sessao.entrou(sessaoNova);
        ir(sessaoNova.trocarSenha ? 'trocar-senha' : INICIAL);
    },
    /** Relê o usuário/empresa (ex.: depois de renomear) e, se pedido, remonta a tela. */
    async recarregarEu(redesenhar = true) {
        await sessao.carregar();
        if (redesenhar) vez.value++;
    },
    /** Remonta a tela atual. */
    redesenhar() { vez.value++; },
});

watch(() => !!sessao.eu, logado => { if (logado) conectar(); else desconectar(); }, { immediate: true });
watch(() => rota.fullPath, () => { erroTela.value = null; });
// Clicar no item do menu da tela em que já se está abre a tela de novo.
// (o roteador recusa ir para o endereço em que já está: é essa recusa que avisa que é para abrir de novo)
roteador.afterEach((para, de, falha) => {
    if (isNavigationFailure(falha, NavigationFailureType.duplicated) || (!falha && para.fullPath === de.fullPath)) vez.value++;
});

// Erro ao abrir uma tela (ex.: a API recusou): mostra a mensagem no lugar da tela, sem derrubar o app.
onErrorCaptured(e => {
    console.error(e);
    erroTela.value = e?.message || 'Não foi possível abrir esta tela.';
    return false;
});
</script>

<template>
    <component :is="comCasca ? Casca : 'div'" :class="comCasca ? null : 'sem-casca'">
        <div v-if="erroTela" class="carregando">{{ erroTela }}</div>
        <RouterView v-else v-slot="{ Component, route }">
            <Suspense v-if="Component" timeout="0">
                <component :is="Component" :key="route.fullPath + '#' + vez" />
                <template #fallback><div class="carregando">Carregando…</div></template>
            </Suspense>
        </RouterView>
    </component>
    <AvisoInstalar />
</template>

<style>
/* A casca antiga escrevia as telas soltas direto no #raiz; este invólucro não pode mudar o desenho. */
.sem-casca { display: contents; }
</style>
