<!-- Portfólio > Tabelas de preço (#/portfolio/tabelas): lista das tabelas. Todos consultam; administrador e gestor montam.
     (a antiga `lista` de telas/tabelas-preco.js; desenhada pela tela Portfolio.vue) -->
<script setup>
import { inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { dataHora } from '@/util/formato.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const gestao = sessao.gerencia;
const tabelas = ref(await api.get('/api/tabelas-preco'));
</script>

<template>
    <div class="cabecalho">
        <div><h1>Portfólio</h1><p class="suave">Tabelas de preço do jeito da sua empresa: as colunas e as linhas que você quiser.</p></div>
        <button v-if="gestao" class="botao" type="button" @click="app.ir('portfolio/tabela/nova')">Nova tabela de preço</button>
    </div>
    <div class="abas" role="tablist">
        <button role="tab" type="button" aria-selected="false" @click="app.ir('portfolio')">Produtos</button>
        <button role="tab" type="button" aria-selected="true" @click="app.ir('portfolio/tabelas')">Tabelas de preço</button>
    </div>
    <div v-if="tabelas.length" class="grade-tabelas">
        <a v-for="t in tabelas" :key="t.id" class="cartao cartao-tabela" :href="'#/portfolio/tabela/' + t.id">
            <strong>{{ t.nome }}</strong>
            <span v-if="t.descricao" class="suave pequeno">{{ t.descricao }}</span>
            <span class="colunas-tabela"><span v-for="(c, i) in t.colunas.slice(0, 6)" :key="i" class="selo">{{ c }}</span><span v-if="t.colunas.length > 6" class="suave pequeno">+{{ t.colunas.length - 6 }}</span></span>
            <span class="suave pequeno">{{ t.linhas }} linha(s) · atualizada {{ dataHora(t.atualizadoEm) }}{{ t.atualizadoPor ? ' por ' + t.atualizadoPor.nome : '' }}</span>
        </a>
    </div>
    <section v-else class="cartao"><div class="vazio"><strong>Nenhuma tabela de preço</strong>
        {{ gestao ? 'Crie uma do zero ou cole a sua planilha do Excel: por exemplo Produto | Velocidade | Mensal 12m | Mensal 24m | Instalação.'
            : 'Peça ao gestor para cadastrar as tabelas de preço.' }}</div></section>
</template>
