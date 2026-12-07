<!-- Relacionamento (#/relacionamento): Carteira de clientes e Contatos dos clientes — o "Pós Venda" do Nexo
     (de telas/relacionamento.js). -->
<script setup>
import { defineAsyncComponent } from 'vue';

const props = defineProps({ params: { type: Array, default: () => [] } });

const ABAS = {
    carteira: ['Carteira', defineAsyncComponent(() => import('./partes/CrmCarteira.vue'))],
    contatos: ['Contatos', defineAsyncComponent(() => import('./partes/Contatos.vue'))],
};
const aba = ABAS[props.params[0]] ? props.params[0] : 'carteira';
</script>

<template>
    <nav class="submenu-crm" aria-label="Relacionamento">
        <div class="submenu-grupo">
            <span class="submenu-titulo">Relacionamento</span>
            <div class="submenu-itens">
                <a v-for="([nome], k) in ABAS" :key="k" :href="'#/relacionamento/' + k" :class="k === aba ? 'ativo' : ''" :aria-current="k === aba ? 'page' : null">{{ nome }}</a>
            </div>
        </div>
    </nav>
    <div data-aba-conteudo>
        <Suspense timeout="0">
            <component :is="ABAS[aba][1]" :key="aba" :params="params" />
            <template #fallback><div class="carregando">Carregando…</div></template>
        </Suspense>
    </div>
</template>
