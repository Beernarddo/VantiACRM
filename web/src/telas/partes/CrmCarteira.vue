<!-- Relacionamento > Carteira: lista de clientes (farol, último contato, "sem contato +30d") — de telas/crm-carteira.js. -->
<script>
import { reactive } from 'vue';

// Filtros sobrevivem entre visitas à tela.
const f = reactive({ q: '', resp: null, situacao: '', farol: '', sem30: false, pagina: 0 });
</script>

<script setup>
import { computed, inject, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { cnpjFmt, data, reais, SITUACAO } from '@/util/formato.js';
import { equipe } from '@/util/dados.js';
import { formOrganizacao } from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import Paginacao from '@/componentes/Paginacao.vue';
import { mesCurto, pctTexto, sentido } from './faturamento-comum.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const FAROIS = ['Verde', 'Amarelo', 'Vermelho'];
const r = ref(null);
const resumo = ref(null);
const time = ref([]);
const busca = ref(f.q);
let relogio, ultima = 0;
onUnmounted(() => clearTimeout(relogio));

async function carregar() {
    const minha = ++ultima;
    const base = new URLSearchParams();
    if (f.q) base.set('q', f.q);
    if (f.resp) base.set('responsavelId', f.resp);
    if (f.situacao) base.set('situacao', f.situacao);
    const lista = new URLSearchParams(base);
    if (f.farol) lista.set('farol', f.farol);
    if (f.sem30) lista.set('semContato30', 'true');
    lista.set('pagina', f.pagina);
    const [itens, totais, pessoas] = await Promise.all([
        api.get('/api/organizacoes?' + lista),
        api.get('/api/organizacoes/resumo?' + base),
        sessao.gerencia ? equipe() : equipe().catch(() => []),
    ]);
    if (minha !== ultima) return;   // chegou uma busca mais nova
    r.value = itens; resumo.value = totais; time.value = pessoas;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

await carregar();

const comFiltros = computed(() => f.q || f.farol || f.sem30 || f.situacao || f.resp);

function mudar(alteracao) { Object.assign(f, alteracao, { pagina: 0 }); recarregar(); }
function digitou() {
    clearTimeout(relogio);
    relogio = setTimeout(() => { f.q = busca.value; f.pagina = 0; recarregar(); }, 350);
}
function abrir(ev, c) {
    if (!ev.target.closest('a, button')) app.ir('organizacao/' + c.id);
}
async function novo() {
    const o = await formOrganizacao();
    if (o) app.ir('organizacao/' + o.id);
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <div><h1>Carteira de clientes</h1>
            <p class="suave">{{ resumo.porSituacao.CLIENTE }} cliente(s) ativo(s) · {{ resumo.porSituacao.PROSPECT }} prospect(s) · {{ resumo.total }} no total</p></div>
        <div class="acoes-ficha">
            <input v-model="busca" type="search" data-busca placeholder="Buscar cliente, CNPJ, telefone..." aria-label="Buscar cliente" style="width:280px" @input="digitou">
            <button class="botao" type="button" @click="novo">Cadastrar cliente</button>
        </div>
    </div>

    <div class="barra-filtros">
        <label class="filtro-inline"><span class="suave pequeno">Responsável</span>
            <select data-resp @change="mudar({ resp: $event.target.value || null })"><option value="" :selected="!f.resp">Todos</option>
                <option v-for="u in time" :key="u.id" :value="u.id" :selected="String(u.id) === String(f.resp ?? '')">{{ u.nome }}</option></select></label>
        <label class="filtro-inline"><span class="suave pequeno">Situação</span>
            <select data-situacao @change="mudar({ situacao: $event.target.value })"><option value="" :selected="!f.situacao">Todas</option>
                <option v-for="(n, k) in SITUACAO" :key="k" :value="k" :selected="k === f.situacao">{{ n }}</option></select></label>
        <button type="button" class="chip" :class="{ ativo: f.sem30 }" :aria-pressed="f.sem30" @click="mudar({ sem30: !f.sem30 })">⏰ Sem contato +30d <span class="contagem">{{ resumo.semContato30 }}</span></button>
    </div>
    <div class="chips" role="group" aria-label="Farol">
        <button type="button" class="chip" :class="{ ativo: !f.farol }" :aria-pressed="!f.farol" @click="mudar({ farol: '' })">Todos os faróis</button>
        <button v-for="x in FAROIS" :key="x" type="button" class="chip" :class="{ ativo: f.farol === x }" :aria-pressed="f.farol === x" @click="mudar({ farol: x })">
            <span class="farol" :class="'farol-' + x.toLowerCase()"><span class="bolinha" aria-hidden="true"></span>{{ x }}</span> <span class="contagem">{{ resumo.porFarol[x] }}</span></button>
        <button type="button" class="chip" :class="{ ativo: f.farol === 'SEM' }" :aria-pressed="f.farol === 'SEM'" @click="mudar({ farol: 'SEM' })">Sem farol <span class="contagem">{{ resumo.porFarol.SEM }}</span></button>
    </div>

    <section class="cartao" style="padding:8px 12px">
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table>
                <thead><tr><th>Cliente</th><th class="opcional">Responsável</th><th>Situação</th><th>Farol</th>
                    <th class="opcional">Contratos</th><th class="opcional num">Faturamento</th><th class="opcional">Status pós-venda</th><th>Último contato</th><th class="opcional">Periodicidade</th></tr></thead>
                <tbody>
                    <tr v-for="c in r.itens" :key="c.id" class="clicavel" :data-id="c.id" @click="abrir($event, c)">
                        <td><a class="forte" :href="'#/organizacao/' + c.id">{{ c.nome }}</a><div class="suave pequeno">{{ cnpjFmt(c.documento) || c.nomeFantasia || '' }}</div></td>
                        <td class="opcional"><template v-if="c.responsavel?.nome">{{ c.responsavel.nome }}</template><span v-else class="suave">—</span></td>
                        <td><Selo tipo="situacao" :valor="c.situacao" /></td>
                        <td><Selo tipo="farol" :valor="c.farol" /></td>
                        <!-- contratosAtivos vem null quando o cliente é de outro vendedor (quem vê não cuida dele). -->
                        <td class="opcional" data-contratos><template v-if="c.contratosAtivos">{{ c.contratosAtivos }} ativo{{ c.contratosAtivos === 1 ? '' : 's' }}<div class="suave pequeno">{{ reais(c.valorMensalContratos) }}/mês</div></template><span v-else class="suave">—</span></td>
                        <!-- O último mês com faturamento do cliente e a variação contra o mês anterior (null = sem dado ou cliente de outro vendedor). -->
                        <td class="opcional num" data-faturamento><template v-if="c.faturamentoUltimoMes != null">{{ reais(c.faturamentoUltimoMes) }}
                            <div class="pequeno"><span class="suave">{{ mesCurto(c.faturamentoMes) }}</span><template v-if="c.faturamentoVariacaoPct != null">{{ ' ' }}<span
                                :class="sentido(c.faturamentoVariacaoPct).classe" :title="'Mês anterior: ' + reais(c.faturamentoMesAnterior)"><span aria-hidden="true">{{ sentido(c.faturamentoVariacaoPct).seta }}</span><span
                                class="so-leitor">{{ sentido(c.faturamentoVariacaoPct).lido }} </span> {{ pctTexto(c.faturamentoVariacaoPct) }}</span></template></div></template><span v-else class="suave">—</span></td>
                        <td class="opcional"><template v-if="c.statusPosVenda">{{ c.statusPosVenda }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="c.ultimoContato">{{ data(c.ultimoContato) }}</template><span v-else class="suave">nunca</span></td>
                        <td class="opcional"><template v-if="c.periodicidade">{{ c.periodicidade }}</template><span v-else class="suave">—</span></td>
                    </tr>
                </tbody>
            </table></div>
            <Paginacao :p="r" @pagina="n => { f.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>Nenhum cliente {{ comFiltros ? 'com esses filtros' : 'cadastrado' }}</strong>
            Cadastre pelo botão "Cadastrar cliente". Venda ganha também transforma a empresa em cliente ativo.</div>
    </section>
</template>
