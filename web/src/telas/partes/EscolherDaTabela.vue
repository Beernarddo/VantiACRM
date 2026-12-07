<!-- Painel "Da tabela de preço" do editor de itens da proposta (o antigo escolherDaTabela de telas/oportunidade.js):
     escolhe a tabela, qual coluna é o preço mensal (e a instalação) e clica na linha. As colunas de texto viram
     a descrição do item.

         <div class="painel-tabela"><EscolherDaTabela @adicionar="item => ..." /></div>

     @adicionar({ descricao, precoMensal, precoInstalacao }). Carrega sozinho ao aparecer; erro sai como aviso. -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { numero, formatar } from './tabelas-preco.js';

const emit = defineEmits(['adicionar']);

const tabelas = ref(null);   // null = ainda carregando
const estado = reactive({ t: null, tabelaId: null, q: '', mensal: null, inst: '' });

async function carregar(id) {
    const t = await api.get('/api/tabelas-preco/' + id);
    const nums = t.colunas.map((c, i) => ({ ...c, i })).filter(c => c.tipo === 'MOEDA' || c.tipo === 'NUMERO');
    estado.mensal = nums.find(c => !/instala/i.test(c.nome))?.i ?? nums[0]?.i ?? null;
    const inst = nums.find(c => /instala/i.test(c.nome));
    estado.inst = inst ? String(inst.i) : '';
    estado.q = '';
    estado.t = t;
    estado.tabelaId = t.id;
}
(async () => {
    const lista = await api.get('/api/tabelas-preco');
    if (lista.length) await carregar(lista[0].id);
    tabelas.value = lista;
})().catch(e => aviso(e.message, 'erro'));

const trocarTabela = () => carregar(estado.tabelaId).catch(err => aviso(err.message, 'erro'));

/** Colunas que podem ser preço (tudo o que não é texto), com a posição na tabela. */
const nums = computed(() => estado.t.colunas.map((c, i) => ({ ...c, i })).filter(c => c.tipo !== 'TEXTO'));
const visiveis = computed(() => {
    const q = estado.q.trim().toLowerCase();
    return estado.t.linhas.map((l, i) => ({ l, i })).filter(({ l }) => !q || l.some(c => c.toLowerCase().includes(q))).slice(0, 200);
});

function usar(l) {
    const t = estado.t;
    const textos = t.colunas.map((c, j) => (c.tipo === 'TEXTO' ? l[j] : '')).filter(Boolean);
    emit('adicionar', {
        descricao: (textos.join(' · ') || t.nome).slice(0, 160),
        precoMensal: estado.mensal == null ? 0 : numero(l[estado.mensal]) ?? 0,
        precoInstalacao: estado.inst === '' ? 0 : numero(l[Number(estado.inst)]) ?? 0,
    });
}
</script>

<template>
    <template v-if="tabelas">
        <p v-if="!tabelas.length" class="suave">Nenhuma tabela de preço cadastrada. Crie em Portfólio › Tabelas de preço.</p>
        <template v-else>
            <div class="grade-3 compacta">
                <div class="campo"><label for="dt-tab">Tabela</label><select id="dt-tab" v-model="estado.tabelaId" @change="trocarTabela">
                    <option v-for="x in tabelas" :key="x.id" :value="x.id">{{ x.nome }}</option></select></div>
                <div class="campo"><label for="dt-mens">Coluna do preço mensal</label><select id="dt-mens" v-model="estado.mensal">
                    <template v-if="nums.length"><option v-for="c in nums" :key="c.i" :value="c.i">{{ c.nome }}</option></template>
                    <option v-else :value="null">(sem coluna de valor)</option></select></div>
                <div class="campo"><label for="dt-inst">Coluna da instalação</label><select id="dt-inst" v-model="estado.inst"><option value="">Nenhuma</option>
                    <option v-for="c in nums" :key="c.i" :value="String(c.i)">{{ c.nome }}</option></select></div>
            </div>
            <input id="dt-q" v-model="estado.q" type="search" placeholder="Buscar linha" aria-label="Buscar linha da tabela" style="margin-bottom:8px">
            <div class="tabela-rolagem painel-tabela-linhas"><table class="tabela-preco">
                <thead><tr><th v-for="(c, j) in estado.t.colunas" :key="j" :class="{ num: c.tipo !== 'TEXTO' }">{{ c.nome }}</th><th></th></tr></thead>
                <tbody><tr v-for="{ l, i } in visiveis" :key="i">
                    <td v-for="(c, j) in estado.t.colunas" :key="j" :class="{ num: c.tipo !== 'TEXTO' }">{{ formatar(l[j], c.tipo) }}</td>
                    <td><button class="botao mini" type="button" @click="usar(l)">Adicionar</button></td></tr></tbody>
            </table></div>
        </template>
    </template>
</template>
