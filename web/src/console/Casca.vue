<!-- Casca do Console logado: menu (gaveta no celular), barra do topo e a tela do endereço atual (#/painel,
     #/contas, #/contas/12, #/planos, #/equipe, #/auditoria, #/conta). Endereço desconhecido abre o painel. -->
<script setup>
import { computed, onErrorCaptured, onMounted, onUnmounted, ref, watch } from 'vue';
import { estado, TELAS } from './estado.js';
import Painel from './telas/Painel.vue';
import Contas from './telas/Contas.vue';
import Conta from './telas/Conta.vue';
import Planos from './telas/Planos.vue';
import Equipe from './telas/Equipe.vue';
import Auditoria from './telas/Auditoria.vue';
import MinhaConta from './telas/MinhaConta.vue';

const props = defineProps({ endereco: { type: String, default: '' } });
defineEmits(['sair']);

const COMPONENTES = { painel: Painel, contas: Contas, planos: Planos, equipe: Equipe, auditoria: Auditoria, conta: MinhaConta };

const partes = computed(() => props.endereco.replace(/^#\/?/, '').split('/'));
const rota = computed(() => (TELAS[partes.value[0]] ? partes.value[0] : 'painel'));
/** "#/contas/12" é a ficha da conta 12; o resto é a tela do menu. */
const naFicha = computed(() => rota.value === 'contas' && !!partes.value[1]);
const tela = computed(() => (naFicha.value ? Conta : COMPONENTES[rota.value]));
const iniciais = computed(() => estado.eu.nome.split(' ').slice(0, 2).map(p => p[0]).join('').toUpperCase());

const menuAberto = ref(false);
/** Mensagem no lugar da tela quando ela não conseguiu abrir (ex.: a API recusou). */
const erroTela = ref(null);
/** A tela atual já terminou de carregar? Erro depois disso (num clique) não a tira do lugar. */
let carregada = false;
const aoCarregar = () => { carregada = true; };

// Tela nova (ou a mesma, aberta de novo): o título volta a ser o do menu. A ficha da conta troca pelo nome dela.
watch([() => props.endereco, () => estado.vez], () => {
    erroTela.value = null;
    carregada = false;
    estado.titulo = TELAS[rota.value][0];
}, { immediate: true });
watch(() => estado.titulo, t => { document.title = t + ' · Console Vantia'; }, { immediate: true });

onErrorCaptured(e => {
    console.error(e);
    if (!carregada) erroTela.value = e?.message || 'Algo deu errado.';
    return false;
});

// Esc fecha a gaveta; util/celular.js pede o mesmo pelo evento `vantia:fechar-menu` (VantiaCelular.fecharMenu()).
const fecharMenu = () => { menuAberto.value = false; };
const teclaMenu = e => { if (e.key === 'Escape') fecharMenu(); };
onMounted(() => {
    document.addEventListener('keydown', teclaMenu);
    window.addEventListener('vantia:fechar-menu', fecharMenu);
});
onUnmounted(() => {
    document.removeEventListener('keydown', teclaMenu);
    window.removeEventListener('vantia:fechar-menu', fecharMenu);
});
</script>

<template>
    <div class="app" :class="{ 'menu-aberto': menuAberto }" @click.self="menuAberto = false">
        <aside class="lateral" aria-label="Menu">
            <div class="nome"><img src="/img/simbolo.svg" alt=""> Vantia <span>Console</span></div>
            <nav>
                <a v-for="([nome, icone], k) in TELAS" :key="k" :href="'#/' + k" :data-rota="k" :class="{ ativo: rota === k }" @click="menuAberto = false">
                    <!-- eslint-disable-next-line vue/no-v-html : traços fixos do próprio código (estado.js) -->
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" v-html="icone" /><span>{{ nome }}</span>
                </a>
            </nav>
            <div class="nav-rodape">
                <div class="cracha">
                    <span class="avatar grande" aria-hidden="true">{{ iniciais }}</span>
                    <div class="cracha-txt"><strong>{{ estado.eu.nome }}</strong><small>Equipe Vantia</small></div>
                </div>
            </div>
        </aside>
        <div class="principal">
            <header class="topo">
                <button class="abrir-menu" type="button" aria-label="Menu" :aria-expanded="menuAberto" @click="menuAberto = !menuAberto">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
                </button>
                <h1 class="topo-titulo" data-titulo>{{ estado.titulo }}</h1>
                <div class="quem">
                    <span class="selo">Console Vantia</span>
                    <button class="botao secundario mini" type="button" @click="$emit('sair')">Sair</button>
                </div>
            </header>
            <main id="tela" class="conteudo" tabindex="-1">
                <div v-if="erroTela" class="carregando">{{ erroTela }}</div>
                <Suspense v-else timeout="0" @resolve="aoCarregar">
                    <component :is="tela" :key="endereco + '#' + estado.vez" v-bind="naFicha ? { id: Number(partes[1]) } : {}" />
                    <template #fallback><div class="carregando">Carregando…</div></template>
                </Suspense>
            </main>
        </div>
    </div>
</template>
