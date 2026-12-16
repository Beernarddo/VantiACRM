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
import { recarregarSeVersaoNova } from './util/versao-nova.js';
roteador.onError(e => { recarregarSeVersaoNova(e); });   // tela de rota que não carrega pelo mesmo motivo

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

// O plano e os módulos podem mudar por fora (a Vantia troca no Console): ao voltar para esta aba,
// relê a conta e, se o que está liberado mudou, o menu acompanha e a tela abre de novo.
let conferidoEm = 0;
async function conferirConta() {
    if (document.visibilityState !== 'visible' || !sessao.eu || Date.now() - conferidoEm < 5000) return;
    conferidoEm = Date.now();
    const antes = JSON.stringify([sessao.eu.empresa?.plano, sessao.eu.empresa?.modulos, sessao.eu.usuario?.papel]);
    try { await sessao.carregar(); } catch { return; }   // sessão caída: o aviso de sessão cuida
    if (sessao.eu && JSON.stringify([sessao.eu.empresa?.plano, sessao.eu.empresa?.modulos, sessao.eu.usuario?.papel]) !== antes) vez.value++;
}
document.addEventListener('visibilitychange', conferirConta);
window.addEventListener('focus', conferirConta);
// Clicar no item do menu da tela em que já se está abre a tela de novo.
// (o roteador recusa ir para o endereço em que já está: é essa recusa que avisa que é para abrir de novo)
roteador.afterEach((para, de, falha) => {
    if (isNavigationFailure(falha, NavigationFailureType.duplicated) || (!falha && para.fullPath === de.fullPath)) vez.value++;
});

// Erro ao abrir uma tela (ex.: a API recusou): mostra a mensagem no lugar da tela, sem derrubar o app.
onErrorCaptured(e => {
    if (recarregarSeVersaoNova(e)) return false;   // saiu versão nova com o app aberto: recarrega em vez de mostrar o erro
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
