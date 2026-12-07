<!-- Visão Geral > Leads: tabela padrão de leads, com filtros e totais (de telas/crm-leads.js).
     Tempo real: lead criado/alterado por outra pessoa recarrega a lista (mesmos filtros e página).
     Gestão: vê a fila de leads sem responsável (filtro e cartão "Sem responsável") e distribui marcando
     as linhas: "Atribuir a…" ou "Distribuir pelo rodízio" (quando há regra ativa). -->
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
import { equipe } from '@/util/dados.js';
import { confirmar } from '@/util/modais.js';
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
/** Ids dos leads marcados na página (gestão), para atribuir ou distribuir de uma vez. */
const marcados = ref([]);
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
    // Só continua marcado o que ainda está na página.
    marcados.value = marcados.value.filter(id => lista.itens.some(l => l.id === id));
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));
recarregarAoVivo('lead.*', carregar);

await carregar();
// Gestão: a equipe (para "Atribuir a…") e se há rodízio ativo (para "Distribuir pelo rodízio").
const [time, temRodizio] = !sessao.gerencia ? [[], false] : await Promise.all([
    equipe().then(l => l.filter(u => u.ativo !== false)).catch(() => []),
    api.get('/api/distribuicao').then(l => l.some(x => x.ativo)).catch(() => false),
]);

const temNota = computed(() => porNota.value || r.value.itens.some(l => l.pontuacao != null));
const comFiltros = computed(() => f.q || f.resp || f.status !== 'TODOS' || f.periodo !== 'tudo');
const todosMarcados = computed(() => r.value.itens.length > 0 && r.value.itens.every(l => marcados.value.includes(l.id)));

function marcarTodos(ev) { marcados.value = ev.target.checked ? r.value.itens.map(l => l.id) : []; }
/** Cartão "Sem responsável": mostra só a fila. */
function verFila() { f.resp = 'sem'; f.pagina = 0; recarregar(); }
async function atribuir(ev) {
    const quem = time.find(u => String(u.id) === ev.target.value);
    ev.target.value = '';
    const n = marcados.value.length;
    if (!quem || !await confirmar('Atribuir leads', `Passar ${n} lead(s) para ${quem.nome}?`, 'Atribuir')) return;
    try {
        const res = await api.post('/api/leads/atribuir', { ids: marcados.value, responsavelId: quem.id });
        aviso(`${res.atribuidos} lead(s) atribuído(s) a ${quem.nome}.`);
        marcados.value = [];
        await carregar();
    } catch (e) { aviso(e.message, 'erro'); }
}
async function distribuir() {
    const n = marcados.value.length;
    if (!await confirmar('Distribuir pelo rodízio', `Aplicar o rodízio aos lead(s) sem responsável entre os ${n} marcado(s)? Quem já tem responsável não muda.`, 'Distribuir')) return;
    try {
        const res = await api.post('/api/leads/distribuir', { ids: marcados.value });
        aviso(`${res.distribuidos} lead(s) distribuído(s) pelo rodízio.` + (res.semRegra ? ` ${res.semRegra} sem regra que sirva continuam na fila.` : ''));
        marcados.value = [];
        await carregar();
    } catch (e) { aviso(e.message, 'erro'); }
}

function ordenarPorNota() { porNota.value = !porNota.value; f.pagina = 0; recarregar(); }
async function importar() { if (await formImportar('leads')) recarregar(); }
async function novo() { if (await formLead()) recarregar(); }
async function abrir(ev, lead) {
    if (ev.target.closest('a, button, input, .marca')) return;
    const res = await formLead(lead);
    if (res?.convertido) app.ir('oportunidade/' + res.convertido.id); else if (res) recarregar();
}
async function converter(lead) {
    const op = await formConverter(lead);
    if (op) app.ir('oportunidade/' + op.id);
}
</script>

<template>
    <CrmFiltros :f="f" :padrao="padrao" :opcoes="{ status: STATUS, rotuloProduto: 'Interesse', produtos: opcoes.interesses, placeholder: 'Razão social, CNPJ, contato, código...', semResponsavel: true }" @mudou="recarregar" />
    <div class="indicadores cinco" :class="{ 'com-fila': sessao.gerencia }">
        <div class="cartao indicador"><div class="rotulo-ind">Total de leads</div><div class="valor">{{ resumo.total }}</div><div class="detalhe">no período</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Novos</div><div class="valor">{{ resumo.novos }}</div><div class="detalhe">ainda sem contato</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Em contato</div><div class="valor">{{ resumo.emContato }}</div><div class="detalhe">{{ resumo.qualificados }} qualificado(s)</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Convertidos</div><div class="valor">{{ resumo.convertidos }}</div>
            <div class="detalhe">{{ resumo.conversao == null ? 'viraram oportunidade' : resumo.conversao + '% de conversão' }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Descartados</div><div class="valor">{{ resumo.descartados }}</div><div class="detalhe">sem interesse</div></div>
        <div v-if="sessao.gerencia" class="cartao indicador cartao-fila" role="button" tabindex="0" title="Ver só os leads sem responsável" data-fila
             @click="verFila" @keydown.enter="verFila">
            <div class="rotulo-ind">Sem responsável</div><div class="valor">{{ resumo.semResponsavel ?? 0 }}</div><div class="detalhe" :class="{ alerta: resumo.semResponsavel > 0 }">{{ resumo.semResponsavel > 0 ? 'na fila para distribuir' : 'fila vazia' }}</div></div>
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
        <div v-if="sessao.gerencia && marcados.length" class="barra-marcados" data-marcados>
            <strong>{{ marcados.length }} marcado(s)</strong>
            <select class="mini" aria-label="Atribuir a" data-atribuir @change="atribuir">
                <option value="">Atribuir a…</option>
                <option v-for="u in time" :key="u.id" :value="u.id">{{ u.nome }}</option>
            </select>
            <button v-if="temRodizio" class="botao secundario mini" type="button" data-distribuir @click="distribuir">Distribuir pelo rodízio</button>
            <button class="botao secundario mini" type="button" @click="marcados = []">Desmarcar</button>
        </div>
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table class="tabela-dados">
                <thead><tr>
                    <th v-if="sessao.gerencia" class="marca"><input type="checkbox" aria-label="Marcar todos da página" :checked="todosMarcados" @change="marcarTodos"></th>
                    <th>#</th><th v-if="temNota" class="num" title="Nota do lead (0 a 100), pelas regras de Configurações › Pontuação de leads">Nota</th><th>Código</th><th>Razão social</th><th>CNPJ</th><th>Contato</th><th>Telefone</th><th>Interesse</th>
                    <th>Status</th><th>Campanha</th><th>Origem</th><th>Responsável</th><th>Inclusão</th><th></th>
                </tr></thead>
                <tbody>
                    <tr v-for="(l, i) in r.itens" :key="l.id" class="clicavel" :data-lead="l.id" @click="abrir($event, l)">
                        <td v-if="sessao.gerencia" class="marca"><input v-model="marcados" type="checkbox" :value="l.id" :aria-label="'Marcar ' + l.razaoSocial"></td>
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
                        <td><template v-if="l.responsavel">{{ l.responsavel.nome }}</template><span v-else class="sem-responsavel">— sem responsável</span></td>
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

<style scoped>
/* Com o cartão da fila (gestão) são seis indicadores; no celular vale a grade de 2 do app.css. */
@media (min-width: 861px) { .indicadores.cinco.com-fila { grid-template-columns: repeat(6, minmax(0, 1fr)); } }
.cartao-fila { cursor: pointer; }
.cartao-fila:hover { border-color: var(--borda-hover); }
.sem-responsavel { color: var(--aviso-texto); font-size: 13px; white-space: nowrap; }
.marca { width: 1%; }
.marca input { width: auto; margin: 0; padding: 0; vertical-align: middle; }
.barra-marcados { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 8px 12px; margin-bottom: 8px;
    background: var(--aviso-fundo); border: 1px solid var(--aviso-borda); border-radius: var(--raio-botao); }
</style>
