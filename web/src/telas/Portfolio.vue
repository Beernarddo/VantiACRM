<!-- Portfólio (#/portfolio): catálogo de produtos com preço de tabela. Todos veem; gestão cadastra. (de telas/portfolio.js)
     #/portfolio/tabelas = lista de tabelas de preço; #/portfolio/tabela/{id|nova} = ver/editar (telas/partes/). -->
<script>
import { reactive } from 'vue';
// Filtros lembrados enquanto a aba está aberta (o antigo `estado` do módulo).
const lembrado = reactive({ inativos: false, q: '' });
</script>

<script setup>
import { computed, defineAsyncComponent, inject, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { reais } from '@/util/formato.js';
import { abrirModal } from '@/util/modais.js';
import FormProduto from './partes/FormProduto.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const SUB = {
    tabelas: defineAsyncComponent(() => import('./partes/TabelasPreco.vue')),
    tabela: defineAsyncComponent(() => import('./partes/TabelaPreco.vue')),
};
const sub = SUB[props.params[0]] || null;

let relogio;
onUnmounted(() => clearTimeout(relogio));

const gestao = sessao.gerencia;
const buscar = () => api.get('/api/produtos?inativos=' + lembrado.inativos);
const lista = ref(sub ? [] : await buscar());
async function recarregar() {
    try { lista.value = await buscar(); } catch (e) { aviso(e.message, 'erro'); }
}

const busca = ref(lembrado.q);
const q = computed(() => lembrado.q.trim().toLowerCase());
const filtrada = computed(() => (q.value
    ? lista.value.filter(p => [p.nome, p.codigo, p.descricao].some(x => (x || '').toLowerCase().includes(q.value)))
    : lista.value));
const aVenda = computed(() => lista.value.filter(p => p.ativo).length);

function aoBuscar() {
    clearTimeout(relogio);
    relogio = setTimeout(() => { lembrado.q = busca.value; recarregar(); }, 250);
}
function mostrarInativos(sim) {
    lembrado.inativos = sim;
    recarregar();
}
async function produto(p) {
    if (await abrirModal(FormProduto, { produto: p })) recarregar();
}
</script>

<template>
    <component :is="sub" v-if="sub" :params="params.slice(1)" />
    <template v-else>
        <div class="cabecalho">
            <div><h1>Portfólio</h1><p class="suave">{{ aVenda }} produto(s) à venda. Use nas propostas das oportunidades.</p></div>
            <div class="acoes-ficha">
                <input v-model="busca" type="search" placeholder="Buscar produto" aria-label="Buscar produto" style="width:220px" @input="aoBuscar">
                <button v-if="gestao" class="botao" type="button" @click="produto(null)">Novo produto</button>
            </div>
        </div>
        <div class="abas" role="tablist">
            <button role="tab" type="button" aria-selected="true">Produtos</button>
            <button role="tab" type="button" aria-selected="false" @click="app.ir('portfolio/tabelas')">Tabelas de preço</button>
        </div>
        <label v-if="gestao" class="tipo" style="margin-bottom:12px"><input type="checkbox" :checked="lembrado.inativos" @change="mostrarInativos($event.target.checked)"><span>Mostrar inativos</span></label>
        <section class="cartao" style="padding:8px 12px">
            <div v-if="filtrada.length" class="tabela-rolagem"><table>
                <thead><tr><th>Produto</th><th class="opcional">Código</th><th class="num">Preço</th><th class="num">Instalação</th><th class="opcional">Unidade</th><th v-if="gestao"></th></tr></thead>
                <tbody>
                    <tr v-for="p in filtrada" :key="p.id" :class="{ inativo: !p.ativo }">
                        <td><strong>{{ p.nome }}</strong> <span v-if="!p.ativo" class="selo cinza">inativo</span>
                            <div v-if="p.descricao" class="suave pequeno">{{ p.descricao }}</div></td>
                        <td class="opcional"><template v-if="p.codigo">{{ p.codigo }}</template><span v-else class="suave">—</span></td>
                        <td class="num"><template v-if="Number(p.precoMensal) > 0">{{ reais(p.precoMensal) }} <span class="suave pequeno">/mês</span></template><template v-else-if="p.precoInstalacao != null">{{ reais(p.precoInstalacao) }} <span class="suave pequeno">único</span></template><span v-else class="suave">—</span></td>
                        <td class="num"><template v-if="Number(p.precoMensal) > 0 && p.precoInstalacao != null">{{ reais(p.precoInstalacao) }}</template><span v-else class="suave">—</span></td>
                        <td class="opcional">{{ p.unidade || '' }}</td>
                        <td v-if="gestao"><button class="botao secundario mini" type="button" @click="produto(p)">Editar</button></td>
                    </tr>
                </tbody>
            </table></div>
            <div v-else class="vazio"><strong>{{ q ? 'Nenhum produto encontrado' : 'Catálogo vazio' }}</strong>
                {{ gestao ? 'Cadastre o que a empresa vende, com o preço de tabela.' : 'Peça ao gestor para cadastrar os produtos.' }}</div>
        </section>
    </template>
</template>
