<!-- Visão Geral > Oportunidades: tabela padrão de oportunidades, com filtros e totais (de telas/crm-oportunidades.js).
     Tempo real: oportunidade criada/alterada por outra pessoa recarrega a lista (mesmos filtros e página). -->
<script>
import { reactive, ref } from 'vue';

// Filtros sobrevivem entre visitas à tela.
const padrao = () => ({ status: 'TODAS', etapa: null, resp: null, produto: null, periodo: 'tudo', de: null, ate: null, q: null, pagina: 0 });
const f = reactive(padrao());
</script>

<script setup>
import { computed, inject } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { reais, reaisCurto, data, cnpjFmt } from '@/util/formato.js';
import { formOportunidade, formImportar } from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import Paginacao from '@/componentes/Paginacao.vue';
import CrmFiltros from './CrmFiltros.vue';
import { query } from './crm-filtros.js';
import { recarregarAoVivo } from './ao-vivo.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();
const vis = k => sessao.campoOp(k).visivel;
const rot = k => sessao.campoOp(k).rotulo;

const STATUS = [['TODAS', 'Todos'], ['ABERTA', 'Em aberto'], ['GANHA', 'Ganhas'], ['PERDIDA', 'Perdidas']];
const r = ref(null);
const resumo = ref(null);
const produtos = ref([]);
const etapas = ref([]);
/** Número da primeira linha da página que está na tela. */
const inicio = ref(0);
let ultima = 0;

async function carregar() {
    const minha = ++ultima;
    const qs = query(f, 'produto');
    const pagina = f.pagina;
    const [lista, totais, prods, ets] = await Promise.all([
        api.get(`/api/oportunidades?${qs}&status=${f.status}&pagina=${pagina}`),
        api.get('/api/oportunidades/resumo?' + qs),
        api.get('/api/oportunidades/produtos'),
        api.get('/api/funil/etapas'),
    ]);
    if (minha !== ultima) return;   // chegou uma busca mais nova
    r.value = lista; resumo.value = totais; produtos.value = prods; etapas.value = ets; inicio.value = pagina * 50;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));
recarregarAoVivo('oportunidade.*', carregar);

await carregar();

const comFiltros = computed(() => f.q || f.status !== 'TODAS' || f.periodo !== 'tudo');

async function importar() { if (await formImportar('oportunidades')) recarregar(); }
async function nova() {
    const op = await formOportunidade({ etapas: etapas.value });
    if (op) app.ir('oportunidade/' + op.id);
}
function abrir(ev, o) {
    if (!ev.target.closest('a, button')) app.ir('oportunidade/' + o.id);
}
</script>

<template>
    <CrmFiltros :f="f" :padrao="padrao" :opcoes="{ status: STATUS, etapas, rotuloProduto: 'Produto', produtos, placeholder: 'Empresa, CNPJ, título, código...' }" @mudou="recarregar" />
    <div class="indicadores cinco">
        <div class="cartao indicador"><div class="rotulo-ind">Total de oportunidades</div><div class="valor">{{ resumo.total }}</div><div class="detalhe">{{ reaisCurto(resumo.valorTotal) }} no período</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Em aberto</div><div class="valor">{{ resumo.abertas }}</div><div class="detalhe">{{ reaisCurto(resumo.valorAberto) }} no funil</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Ganhas</div><div class="valor">{{ resumo.ganhas }}</div><div class="detalhe">{{ reaisCurto(resumo.valorGanho) }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Perdidas</div><div class="valor">{{ resumo.perdidas }}</div><div class="detalhe">fechadas sem venda</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Conversão</div><div class="valor">{{ resumo.conversao == null ? '—' : resumo.conversao + '%' }}</div>
            <div class="detalhe">{{ resumo.ganhas }} de {{ resumo.ganhas + resumo.perdidas }} fechada(s)</div></div>
    </div>
    <section class="cartao tabela-crm">
        <div class="tabela-topo">
            <h2>Oportunidades <span class="suave pequeno">{{ r.total }} registro(s)</span></h2>
            <div class="acoes-ficha">
                <button v-if="sessao.temModulo('integracoes')" class="botao secundario" type="button" @click="importar">Importar planilha</button>
                <button class="botao" type="button" @click="nova">Nova oportunidade</button>
            </div>
        </div>
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table class="tabela-dados">
                <thead><tr>
                    <th>#</th><th>Código</th><th>Empresa</th><th>CNPJ</th><th v-if="vis('produto')">{{ rot('produto') }}</th><th v-if="vis('tipo')">{{ rot('tipo') }}</th><th>Status</th>
                    <th>Responsável</th><th>Inclusão</th><th>Previsão</th><th v-if="vis('mensalidade')" class="num">{{ rot('mensalidade') }}</th><th v-if="vis('instalacao')" class="num">{{ rot('instalacao') }}</th><th class="num">{{ rot('valor') }}</th>
                </tr></thead>
                <tbody>
                    <tr v-for="(o, i) in r.itens" :key="o.id" class="clicavel" :data-op="o.id" @click="abrir($event, o)">
                        <td class="suave">{{ inicio + i + 1 }}</td>
                        <td class="suave" :title="o.codigoExterno || null">{{ o.codigoExterno ? String(o.codigoExterno).split(':').pop() : '—' }}</td>
                        <td><a class="forte" :href="'#/oportunidade/' + o.id">{{ o.organizacao?.nome || o.titulo }}</a>
                            <div v-if="o.organizacao" class="suave pequeno">{{ o.titulo }}</div></td>
                        <td><template v-if="cnpjFmt(o.cnpj)">{{ cnpjFmt(o.cnpj) }}</template><span v-else class="suave">—</span></td>
                        <td v-if="vis('produto')"><template v-if="o.produto">{{ o.produto }}</template><span v-else class="suave">—</span></td>
                        <td v-if="vis('tipo')"><template v-if="o.tipo">{{ o.tipo }}</template><span v-else class="suave">—</span></td>
                        <td><span v-if="o.status === 'ABERTA'" class="selo">{{ o.etapa.nome }}</span><Selo v-else tipo="status" :valor="o.status" /></td>
                        <td>{{ o.responsavel.nome }}</td>
                        <td>{{ data(o.criadoEm) }}</td>
                        <td><span :class="o.previsaoVencida ? 'selo vermelho' : ''">{{ data(o.previsaoFechamento) }}</span></td>
                        <td v-if="vis('mensalidade')" class="num"><span v-if="o.mensalidade == null" class="suave">—</span><template v-else>{{ reais(o.mensalidade) }}</template></td>
                        <td v-if="vis('instalacao')" class="num"><span v-if="o.instalacao == null" class="suave">—</span><template v-else>{{ reais(o.instalacao) }}</template></td>
                        <td class="num"><strong>{{ reais(o.valor) }}</strong></td>
                    </tr>
                </tbody>
            </table></div>
            <Paginacao :p="r" @pagina="n => { f.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>Nenhuma oportunidade {{ comFiltros ? 'com esses filtros' : 'cadastrada' }}</strong>
            Gere a partir de um lead, crie pelo botão "Nova oportunidade" ou deixe a integração preencher.</div>
    </section>
</template>
