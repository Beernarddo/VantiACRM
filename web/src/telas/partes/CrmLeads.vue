<!-- Visão Geral > Leads: tabela padrão de leads, com filtros e totais (de telas/crm-leads.js).
     Tempo real: lead criado/alterado por outra pessoa recarrega a lista (mesmos filtros e página). -->
<script>
import { reactive, ref } from 'vue';

// Filtros e ordenação sobrevivem entre visitas à tela.
const padrao = () => ({ status: 'TODOS', resp: null, produto: null, periodo: 'tudo', de: null, ate: null, q: null, pagina: 0 });
const f = reactive(padrao());
const porNota = ref(false);
</script>

<script setup>
import { computed, inject } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { data, cnpjFmt, STATUS_LEAD } from '@/util/formato.js';
import { formLead, formConverter, formImportar } from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import Paginacao from '@/componentes/Paginacao.vue';
import CrmFiltros from './CrmFiltros.vue';
import { query } from './crm-filtros.js';
import { recarregarAoVivo } from './ao-vivo.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const STATUS = [['TODOS', 'Todos'], ...Object.entries(STATUS_LEAD)];
const r = ref(null);
const resumo = ref(null);
const opcoes = ref(null);
/** Número da primeira linha da página que está na tela. */
const inicio = ref(0);
let ultima = 0;

async function carregar() {
    const minha = ++ultima;
    const qs = query(f, 'interesse');
    const pagina = f.pagina;
    const [lista, totais, ops] = await Promise.all([
        api.get(`/api/leads?${qs}&status=${f.status}&pagina=${pagina}${porNota.value ? '&ordem=nota' : ''}`),
        api.get('/api/leads/resumo?' + qs),
        api.get('/api/leads/opcoes'),
    ]);
    if (minha !== ultima) return;   // chegou uma busca mais nova
    r.value = lista; resumo.value = totais; opcoes.value = ops; inicio.value = pagina * 50;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));
recarregarAoVivo('lead.*', carregar);

await carregar();

const temNota = computed(() => porNota.value || r.value.itens.some(l => l.pontuacao != null));
const comFiltros = computed(() => f.q || f.status !== 'TODOS' || f.periodo !== 'tudo');

function ordenarPorNota() { porNota.value = !porNota.value; f.pagina = 0; recarregar(); }
async function importar() { if (await formImportar('leads')) recarregar(); }
async function novo() { if (await formLead()) recarregar(); }
async function abrir(ev, lead) {
    if (ev.target.closest('a, button')) return;
    const res = await formLead(lead);
    if (res?.convertido) app.ir('oportunidade/' + res.convertido.id); else if (res) recarregar();
}
async function converter(lead) {
    const op = await formConverter(lead);
    if (op) app.ir('oportunidade/' + op.id);
}
</script>

<template>
    <CrmFiltros :f="f" :padrao="padrao" :opcoes="{ status: STATUS, rotuloProduto: 'Interesse', produtos: opcoes.interesses, placeholder: 'Razão social, CNPJ, contato, código...' }" @mudou="recarregar" />
    <div class="indicadores cinco">
        <div class="cartao indicador"><div class="rotulo-ind">Total de leads</div><div class="valor">{{ resumo.total }}</div><div class="detalhe">no período</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Novos</div><div class="valor">{{ resumo.novos }}</div><div class="detalhe">ainda sem contato</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Em contato</div><div class="valor">{{ resumo.emContato }}</div><div class="detalhe">{{ resumo.qualificados }} qualificado(s)</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Convertidos</div><div class="valor">{{ resumo.convertidos }}</div>
            <div class="detalhe">{{ resumo.conversao == null ? 'viraram oportunidade' : resumo.conversao + '% de conversão' }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Descartados</div><div class="valor">{{ resumo.descartados }}</div><div class="detalhe">sem interesse</div></div>
    </div>
    <section class="cartao tabela-crm">
        <div class="tabela-topo">
            <h2>Leads <span class="suave pequeno">{{ r.total }} registro(s)</span></h2>
            <div class="acoes-ficha">
                <button v-if="temNota" class="botao secundario" type="button" :aria-pressed="porNota" @click="ordenarPorNota">{{ porNota ? 'Ordenado por nota ✓' : 'Ordenar por nota' }}</button>
                <button v-if="sessao.temModulo('integracoes')" class="botao secundario" type="button" @click="importar">Importar planilha</button>
                <button class="botao" type="button" @click="novo">Novo lead</button>
            </div>
        </div>
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table class="tabela-dados">
                <thead><tr>
                    <th>#</th><th v-if="temNota" class="num" title="Nota do lead (0 a 100), pelas regras de Configurações › Pontuação de leads">Nota</th><th>Código</th><th>Razão social</th><th>CNPJ</th><th>Contato</th><th>Telefone</th><th>Interesse</th>
                    <th>Status</th><th>Campanha</th><th>Origem</th><th>Responsável</th><th>Inclusão</th><th></th>
                </tr></thead>
                <tbody>
                    <tr v-for="(l, i) in r.itens" :key="l.id" class="clicavel" :data-lead="l.id" @click="abrir($event, l)">
                        <td class="suave">{{ inicio + i + 1 }}</td>
                        <td v-if="temNota" class="num"><Selo tipo="nota" :valor="l.pontuacao" /></td>
                        <td class="suave">{{ l.codigoExterno || '—' }}</td>
                        <td><strong>{{ l.razaoSocial }}</strong></td>
                        <td><template v-if="cnpjFmt(l.cnpj)">{{ cnpjFmt(l.cnpj) }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="l.contatoNome">{{ l.contatoNome }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="l.telefone">{{ l.telefone }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="l.interesse">{{ l.interesse }}</template><span v-else class="suave">—</span></td>
                        <td><Selo tipo="lead" :valor="l.status" /></td>
                        <td><template v-if="l.campanha">{{ l.campanha }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="l.origem">{{ l.origem }}</template><span v-else class="suave">—</span></td>
                        <td>{{ l.responsavel.nome }}</td>
                        <td>{{ data(l.criadoEm) }}</td>
                        <td><a v-if="l.status === 'CONVERTIDO'" class="botao secundario mini" :href="'#/oportunidade/' + l.oportunidadeId">Ver oportunidade</a>
                            <button v-else class="botao mini" type="button" @click="converter(l)">Gerar oportunidade</button></td>
                    </tr>
                </tbody>
            </table></div>
            <Paginacao :p="r" @pagina="n => { f.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>Nenhum lead {{ comFiltros ? 'com esses filtros' : 'cadastrado' }}</strong>
            Cadastre pelo botão "Novo lead". A integração com outro CRM vai preencher esta mesma tabela.</div>
    </section>
</template>
