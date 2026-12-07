<!-- Portfólio > uma tabela de preço (#/portfolio/tabela/{id}): ver, buscar, baixar CSV, imprimir, duplicar, excluir.
     #/portfolio/tabela/nova abre direto a planilha de edição.
     (o antigo `detalhe` de telas/tabelas-preco.js; desenhado pela tela Portfolio.vue) -->
<script setup>
import { computed, inject, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { dataHora } from '@/util/formato.js';
import { confirmar } from '@/util/modais.js';
import { baixarCsv, formatar } from './tabelas-preco.js';
import TabelaPrecoEditor from './TabelaPrecoEditor.vue';

// params = o que vem depois de "portfolio/tabela": ['12'] ou ['nova'].
const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

const NOVA = { id: null, nome: '', descricao: '', colunas: [{ nome: 'Produto', tipo: 'TEXTO' }, { nome: 'Preço', tipo: 'MOEDA' }], linhas: [['', ''], ['', ''], ['', '']] };
const nova = props.params[0] === 'nova';
const t = ref(nova ? NOVA : await api.get('/api/tabelas-preco/' + Number(props.params[0])));
const editando = ref(nova);
const q = ref('');

const linhas = computed(() => {
    const termo = q.value.trim().toLowerCase();
    return termo ? t.value.linhas.filter(l => l.some(c => String(c ?? '').toLowerCase().includes(termo))) : t.value.linhas;
});

function cancelouEdicao() {
    if (t.value.id) editando.value = false; else app.ir('portfolio/tabelas');
}
async function salvou(salva) {
    // Tabela nova: vai para o endereço dela. Tabela que já existia: relê e volta a mostrar.
    if (!t.value.id) { app.ir('portfolio/tabela/' + salva.id); return; }
    try { t.value = await api.get('/api/tabelas-preco/' + salva.id); } catch { t.value = { ...t.value, ...salva }; }
    editando.value = false;
}

const imprimir = () => window.print();
async function duplicar() {
    try { const c = await api.post(`/api/tabelas-preco/${t.value.id}/duplicar`); aviso('Tabela duplicada.'); app.ir('portfolio/tabela/' + c.id); }
    catch (e) { aviso(e.message, 'erro'); }
}
async function excluir() {
    if (!await confirmar('Excluir tabela', `"${t.value.nome}" sai do Portfólio.`, 'Excluir', true)) return;
    try { await api.del('/api/tabelas-preco/' + t.value.id); aviso('Tabela excluída.'); app.ir('portfolio/tabelas'); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <TabelaPrecoEditor v-if="editando" :original="t" @cancelar="cancelouEdicao" @salva="salvou" />
    <template v-else>
        <a class="voltar nao-imprimir" href="#/portfolio/tabelas">← Tabelas de preço</a>
        <div class="cabecalho">
            <div><h1>{{ t.nome }}</h1>
                <p class="suave">{{ t.descricao ? t.descricao + ' · ' : '' }}Atualizada {{ dataHora(t.atualizadoEm) }}{{ t.atualizadoPor ? ' por ' + t.atualizadoPor.nome : '' }}</p></div>
            <div class="acoes-ficha nao-imprimir">
                <button v-if="t.podeEditar" class="botao" type="button" @click="editando = true">Editar</button>
                <button class="botao secundario" type="button" @click="baixarCsv(t)">Baixar CSV</button>
                <button class="botao secundario" type="button" @click="imprimir">Imprimir</button>
                <template v-if="t.podeEditar">
                    <button class="botao secundario" type="button" @click="duplicar">Duplicar</button>
                    <button class="botao secundario" type="button" @click="excluir">Excluir</button>
                </template>
            </div>
        </div>
        <section class="cartao" style="padding:12px">
            <input v-model="q" type="search" class="nao-imprimir" placeholder="Buscar nesta tabela" aria-label="Buscar nesta tabela" style="max-width:320px;margin-bottom:8px">
            <div>
                <template v-if="linhas.length">
                    <div class="tabela-rolagem alta"><table class="tabela-preco">
                        <thead><tr><th v-for="(c, j) in t.colunas" :key="j" :class="{ num: c.tipo !== 'TEXTO' }">{{ c.nome }}</th></tr></thead>
                        <tbody><tr v-for="(l, i) in linhas" :key="i"><td v-for="(c, j) in t.colunas" :key="j" :class="{ num: c.tipo !== 'TEXTO' }">{{ formatar(l[j], c.tipo) }}</td></tr></tbody>
                    </table></div>
                    <p class="suave pequeno" style="margin:8px 4px 0">{{ linhas.length }} de {{ t.linhas.length }} linha(s)</p>
                </template>
                <div v-else class="vazio"><strong>{{ q.trim() ? 'Nada encontrado' : 'Tabela vazia' }}</strong></div>
            </div>
        </section>
    </template>
</template>
