<!-- Lista de oportunidades (#/oportunidades), com abas por status, busca e filtro de responsável
     (de telas/oportunidades.js). -->
<script>
import { reactive } from 'vue';

// Busca, responsável e página sobrevivem entre visitas à tela.
const estado = reactive({ q: '', resp: null, pagina: 0 });
</script>

<script setup>
import { inject, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { reais, data } from '@/util/formato.js';
import { formOportunidade } from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import Paginacao from '@/componentes/Paginacao.vue';
import FiltroResponsavel from '@/componentes/FiltroResponsavel.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

const ABAS = { abertas: ['ABERTA', 'Abertas'], ganhas: ['GANHA', 'Ganhas'], perdidas: ['PERDIDA', 'Perdidas'], todas: ['TODAS', 'Todas'] };
const aba = ABAS[props.params[0]] ? props.params[0] : 'abertas';
const [status] = ABAS[aba];

const r = ref(null);
const busca = ref(estado.q);
let relogio, ultima = 0;
onUnmounted(() => clearTimeout(relogio));

async function carregar() {
    const minha = ++ultima;
    const qs = new URLSearchParams({ status, q: estado.q, pagina: estado.pagina });
    if (estado.resp) qs.set('responsavelId', estado.resp);
    const lista = await api.get('/api/oportunidades?' + qs);
    if (minha === ultima) r.value = lista;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

await carregar();

function trocarAba(k) { estado.pagina = 0; app.ir('oportunidades/' + k); }
function digitou() {
    clearTimeout(relogio);
    relogio = setTimeout(() => { estado.q = busca.value; estado.pagina = 0; recarregar(); }, 300);
}
function mudouResponsavel(v) { estado.resp = v; estado.pagina = 0; recarregar(); }
async function nova() {
    const op = await formOportunidade();
    if (op) app.ir('oportunidade/' + op.id);
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Oportunidades</h1><p class="suave">{{ r.total }} encontrada(s)</p></div>
        <button class="botao" type="button" @click="nova">Nova oportunidade</button>
    </div>
    <div class="abas" role="tablist">
        <button v-for="([, nome], k) in ABAS" :key="k" role="tab" type="button" :aria-selected="k === aba" :data-aba="k" @click="trocarAba(k)">{{ nome }}</button>
    </div>
    <div class="barra-filtros">
        <input v-model="busca" type="search" data-busca-lista placeholder="Buscar por título ou empresa" aria-label="Buscar" @input="digitou">
        <FiltroResponsavel :model-value="estado.resp" @update:model-value="mudouResponsavel" />
    </div>
    <div class="cartao" style="padding:8px 12px">
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table>
                <thead><tr>
                    <th>Oportunidade</th><th class="opcional">Empresa</th><th>{{ status === 'ABERTA' ? 'Etapa' : 'Situação' }}</th>
                    <th class="num">Valor</th><th class="opcional">Responsável</th>
                    <th class="opcional">{{ status === 'ABERTA' ? 'Previsão' : 'Fechada em' }}</th>
                </tr></thead>
                <tbody>
                    <tr v-for="o in r.itens" :key="o.id">
                        <td><a class="forte" :href="'#/oportunidade/' + o.id">{{ o.titulo }}</a></td>
                        <td class="opcional"><template v-if="o.organizacao?.nome">{{ o.organizacao.nome }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="o.status === 'ABERTA'">{{ o.etapa.nome }}</template><Selo v-else tipo="status" :valor="o.status" /></td>
                        <td class="num">{{ reais(o.valor) }}</td>
                        <td class="opcional">{{ o.responsavel.nome }}</td>
                        <td class="opcional"><span v-if="o.status === 'ABERTA'" :class="o.previsaoVencida ? 'selo vermelho' : ''">{{ data(o.previsaoFechamento) }}</span>
                            <template v-else>{{ data(o.fechadaEm) }}</template></td>
                    </tr>
                </tbody>
            </table></div>
            <Paginacao :p="r" @pagina="n => { estado.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>Nenhuma oportunidade aqui</strong>{{ estado.q ? 'Tente outra busca.' : 'Crie uma nova pelo botão acima.' }}</div>
    </div>
</template>
