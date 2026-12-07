<!-- CRM (#/crm): cadastro e prospecção — Buscar, Criar lead, Criar oportunidade (de telas/crm.js).
     Tabelas de Leads/Oportunidades com totais ficam na Visão Geral; Carteira e Contatos, no Relacionamento. -->
<script setup>
import { defineAsyncComponent } from 'vue';
import { useRouter } from 'vue-router';
import { useSessao } from '@/lojas/sessao.js';

const props = defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();
const roteador = useRouter();

const GRUPOS = [
    ['Prospecção', {
        buscar: ['Buscar', defineAsyncComponent(() => import('./partes/CrmBuscar.vue'))],
        'criar-lead': ['Criar lead', defineAsyncComponent(() => import('./partes/CrmCriarLead.vue'))],
        'criar-oportunidade': ['Criar oportunidade', defineAsyncComponent(() => import('./partes/CrmCriarOportunidade.vue'))],
    }],
];
const TODAS = Object.assign({}, ...GRUPOS.map(([, abas]) => abas));
// Endereços que mudaram de lugar.
const MUDOU = {
    leads: 'visao-geral/leads', oportunidades: 'visao-geral/oportunidades',
    carteira: 'relacionamento/carteira', empresas: 'relacionamento/carteira', contatos: 'relacionamento/contatos',
};

const mudou = MUDOU[props.params[0]];
if (mudou) roteador.replace('/' + mudou);

// Sem prospecção (Personalização): some o Criar lead.
const comLeads = sessao.moduloLigado('leads');
const grupos = GRUPOS.map(([g, abas]) => [g, Object.fromEntries(Object.entries(abas).filter(([k]) => k !== 'criar-lead' || comLeads))]);
const aba = TODAS[props.params[0]] && (props.params[0] !== 'criar-lead' || comLeads) ? props.params[0] : 'buscar';
</script>

<template>
    <template v-if="!mudou">
        <nav class="submenu-crm" aria-label="CRM">
            <div v-for="[grupo, abas] in grupos" :key="grupo" class="submenu-grupo">
                <span class="submenu-titulo">{{ grupo }}</span>
                <div class="submenu-itens">
                    <a v-for="([nome], k) in abas" :key="k" :href="'#/crm/' + k" :class="k === aba ? 'ativo' : ''" :aria-current="k === aba ? 'page' : null">{{ nome }}</a>
                </div>
            </div>
        </nav>
        <div data-aba-conteudo>
            <Suspense timeout="0">
                <component :is="TODAS[aba][1]" :key="aba" :params="params" />
                <template #fallback><div class="carregando">Carregando…</div></template>
            </Suspense>
        </div>
    </template>
</template>
