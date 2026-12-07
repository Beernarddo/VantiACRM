<!-- Visão Geral (#/visao-geral): abas Prioridades do dia, Oportunidades, Leads, Atividades, Metas e Previsão
     (de telas/visao-geral.js). Oportunidades e Leads são as tabelas com filtros e totais (partes/CrmOportunidades.vue
     e partes/CrmLeads.vue); em Oportunidades, abaixo da tabela, o funil por etapa e por responsável. -->
<script>
import { reactive } from 'vue';

// Período e responsável da aba Atividades sobrevivem entre visitas à tela.
const estado = reactive({ periodo: 'mes', de: null, ate: null, resp: null });
</script>

<script setup>
import { computed, defineAsyncComponent, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { equipe } from '@/util/dados.js';
import { reais, reaisCurto, data, TIPO_ATIVIDADE } from '@/util/formato.js';
import Barras from '@/componentes/Barras.vue';
import ItemAtividade from '@/componentes/ItemAtividade.vue';
import AbasVisaoGeral, { abasVisiveis } from './partes/AbasVisaoGeral.vue';
import { recarregarAoVivo } from './partes/ao-vivo.js';

const props = defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();

const PERIODOS = { tudo: 'Tudo', hoje: 'Hoje', mes: 'Mês vigente', personalizado: 'Personalizado' };
const SUB = {
    prioridades: defineAsyncComponent(() => import('./partes/Prioridades.vue')),
    previsao: defineAsyncComponent(() => import('./partes/Previsao.vue')),
    metas: defineAsyncComponent(() => import('./partes/Metas.vue')),
    leads: defineAsyncComponent(() => import('./partes/CrmLeads.vue')),
    oportunidades: defineAsyncComponent(() => import('./partes/CrmOportunidades.vue')),
};
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

const aba = abasVisiveis(sessao)[props.params[0]] ? props.params[0] : 'oportunidades';

// ---------- aba Oportunidades: gráficos abaixo da tabela ----------
/** `oportunidades` de /api/visao-geral (sem filtros). null = ainda não chegou (ou falhou): não desenha. */
const graficos = ref(null);
async function carregarGraficos() { graficos.value = (await api.get('/api/visao-geral')).oportunidades; }
if (aba === 'oportunidades') {
    recarregarAoVivo('oportunidade.*', carregarGraficos);   // tempo real: acompanha a tabela
    carregarGraficos().catch(() => { });
}
const porEtapa = computed(() => graficos.value.porEtapa.map(e => ({
    rotulo: e.etapa.nome, valor: e.quantidade, texto: `${e.quantidade} · ${reaisCurto(e.valor)}`, href: '#/pipeline',
    dica: `${e.etapa.nome}: ${e.quantidade} oportunidade(s), ${reais(e.valor)}, chance ${e.probabilidade}%`,
})));
const abertasPorResponsavel = computed(() => graficos.value.abertasPorResponsavel.map(p => ({
    rotulo: p.responsavel.nome, valor: Number(p.valor), texto: `${reaisCurto(p.valor)} · ${p.quantidade}`,
})));

// ---------- aba Atividades ----------
/** O que está na tela: { A, O, pendentes, textoPeriodo }. */
const v = ref(null);
const time = ref([]);
const campoDe = ref(estado.de || '');
const campoAte = ref(estado.ate || '');

function intervalo() {
    const hoje = new Date();
    if (estado.periodo === 'hoje') return [iso(hoje), iso(hoje)];
    if (estado.periodo === 'mes') return [iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)), iso(hoje)];
    if (estado.periodo === 'personalizado') return [estado.de, estado.ate];
    return [null, null];
}

async function carregar() {
    const periodo = estado.periodo;
    const [de, ate] = intervalo();
    const qs = new URLSearchParams();
    if (de) qs.set('de', de);
    if (ate) qs.set('ate', ate);
    if (estado.resp) qs.set('responsavelId', estado.resp);
    const resp = estado.resp ? `&responsavelId=${estado.resp}` : '';

    const [geral, [atrasadas, hoje], pessoas] = await Promise.all([
        api.get('/api/visao-geral?' + qs),
        Promise.all([api.get('/api/atividades?filtro=atrasadas' + resp), api.get('/api/atividades?filtro=hoje' + resp)]),
        sessao.gerencia ? equipe() : Promise.resolve([]),
    ]);
    time.value = pessoas;
    v.value = {
        A: geral.atividades, O: geral.oportunidades,
        pendentes: [...atrasadas.itens, ...hoje.itens].slice(0, 12),
        textoPeriodo: periodo === 'tudo' ? 'todo o período' : de === ate ? data(de) : `${data(de)} a ${data(ate)}`,
    };
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

if (aba === 'atividades') await carregar();

const porTipo = computed(() => v.value.A.concluidasPorTipo.filter(t => t.quantidade > 0)
    .map(t => ({ rotulo: TIPO_ATIVIDADE[t.chave], valor: t.quantidade, texto: String(t.quantidade) })));
const porResponsavel = computed(() => v.value.A.concluidasPorResponsavel
    .map(p => ({ rotulo: p.responsavel.nome, valor: p.quantidade, texto: String(p.quantidade) })));

function escolherPeriodo(k) {
    estado.periodo = k;
    if (k === 'personalizado' && !estado.de) {
        const hoje = new Date();
        estado.de = iso(new Date(hoje.getFullYear(), hoje.getMonth(), 1)); estado.ate = iso(hoje);
    }
    campoDe.value = estado.de || ''; campoAte.value = estado.ate || '';
    recarregar();
}
function escolherResponsavel(ev) { estado.resp = ev.target.value || null; recarregar(); }
function aplicar() {
    if (!campoDe.value || !campoAte.value) return aviso('Escolha as duas datas.', 'erro');
    estado.de = campoDe.value; estado.ate = campoAte.value;
    recarregar();
}
</script>

<template>
    <!-- Prioridades do dia e Previsão: a sub-tela desenha o próprio cabeçalho e recebe as abas no <slot>. -->
    <component :is="SUB[aba]" v-if="aba === 'prioridades' || aba === 'previsao'" :params="params.slice(1)"><AbasVisaoGeral :aba="aba" /></component>

    <template v-else-if="aba === 'metas'">
        <div class="cabecalho" style="margin-bottom:12px"><div><h1>Visão Geral</h1>
            <p class="suave">Metas do mês por pessoa e o ranking de vendas.</p></div></div>
        <AbasVisaoGeral aba="metas" />
        <div data-metas>
            <Suspense timeout="0">
                <component :is="SUB.metas" :params="params.slice(1)" />
                <template #fallback><div class="carregando">Carregando…</div></template>
            </Suspense>
        </div>
    </template>

    <!-- Oportunidades e Leads: as tabelas com filtros e totais (como a Visão Geral do Nexo). -->
    <template v-else-if="aba !== 'atividades'">
        <div class="cabecalho" style="margin-bottom:12px">
            <div>
                <h1>Visão Geral</h1>
                <p class="suave">{{ aba === 'leads' ? 'Leads da base, com os totais. Filtre por status, responsável, interesse e período.'
                    : 'Oportunidades da base, com os totais. Filtre por status, etapa, responsável, produto e período.' }}</p>
            </div>
        </div>
        <AbasVisaoGeral :aba="aba" />
        <div data-tabela>
            <Suspense timeout="0">
                <component :is="SUB[aba]" :params="params.slice(1)" />
                <template #fallback><div class="carregando">Carregando…</div></template>
            </Suspense>
        </div>
        <div data-graficos>
            <div v-if="aba === 'oportunidades' && graficos" class="grade-2" style="align-items:start">
                <section class="cartao">
                    <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Oportunidades / Etapa</h2><a class="pequeno" href="#/pipeline">Abrir pipeline</a></div>
                    <p class="suave pequeno">Abertas agora, em quantidade.</p>
                    <Barras :itens="porEtapa" vazio="Nenhuma oportunidade aberta." />
                </section>
                <section class="cartao">
                    <h2>Abertas por responsável</h2>
                    <p class="suave pequeno">Valor no funil de cada pessoa.</p>
                    <Barras :itens="abertasPorResponsavel" vazio="Nenhuma oportunidade aberta." />
                </section>
            </div>
        </div>
    </template>

    <template v-else>
        <div class="cabecalho">
            <div>
                <h1>Visão Geral</h1>
                <p class="suave"><strong>{{ v.O.abertas }}</strong> oportunidade(s) aberta(s) · <strong>{{ v.A.atrasadas + v.A.hoje }}</strong> atividade(s) para hoje ou atrasada(s)</p>
            </div>
            <div class="periodo" role="group" aria-label="Período">
                <button v-for="(nome, k) in PERIODOS" :key="k" type="button" :data-periodo="k" :aria-pressed="k === estado.periodo" @click="escolherPeriodo(k)">{{ nome }}</button>
            </div>
        </div>

        <AbasVisaoGeral :aba="aba" />

        <div v-if="sessao.gerencia || estado.periodo === 'personalizado'" class="cartao filtros">
            <div v-if="sessao.gerencia" class="campo"><label for="vg-resp">Responsável</label>
                <select id="vg-resp" data-resp @change="escolherResponsavel">
                    <option value="" :selected="!estado.resp">Toda a equipe</option>
                    <option v-for="u in time" :key="u.id" :value="u.id" :selected="String(u.id) === String(estado.resp ?? '')">{{ u.nome }}</option>
                </select></div>
            <template v-if="estado.periodo === 'personalizado'">
                <div class="campo"><label for="vg-de">De</label><input id="vg-de" v-model="campoDe" type="date"></div>
                <div class="campo"><label for="vg-ate">Até</label><input id="vg-ate" v-model="campoAte" type="date"></div>
                <div class="campo"><span class="rotulo">&nbsp;</span><button class="botao secundario" type="button" @click="aplicar">Aplicar</button></div>
            </template>
        </div>

        <div class="indicadores">
            <a class="indicador-link" href="#/agenda/atrasadas"><div class="cartao indicador destaque-alerta">
                <div class="rotulo-ind">Atrasadas</div><div class="valor">{{ v.A.atrasadas }}</div>
                <div class="detalhe" :class="{ alerta: v.A.atrasadas }">{{ v.A.atrasadas ? 'precisam de atenção' : 'nada atrasado' }}</div></div></a>
            <a class="indicador-link" href="#/agenda/hoje"><div class="cartao indicador">
                <div class="rotulo-ind">Para hoje</div><div class="valor">{{ v.A.hoje }}</div><div class="detalhe">ainda pendentes</div></div></a>
            <a class="indicador-link" href="#/agenda/proximas"><div class="cartao indicador">
                <div class="rotulo-ind">Próximos 7 dias</div><div class="valor">{{ v.A.proximos7Dias }}</div><div class="detalhe">agendadas</div></div></a>
            <div class="cartao indicador">
                <div class="rotulo-ind">Concluídas</div><div class="valor">{{ v.A.concluidas }}</div>
                <div class="detalhe">{{ v.A.ligacoes }} ligação(ões) · {{ v.A.ligacoesAtendidas }} atendida(s) · {{ v.textoPeriodo }}</div></div>
        </div>
        <div class="grade-2" style="align-items:start">
            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Atrasadas e de hoje</h2><a class="pequeno" href="#/agenda">Abrir agenda</a></div>
                <ul v-if="v.pendentes.length" class="atividades">
                    <ItemAtividade v-for="a in v.pendentes" :key="a.id" :a="a" mostrar-vinculo @mudou="recarregar" />
                </ul>
                <p v-else class="suave">Nada pendente para hoje.</p>
            </section>
            <div>
                <section class="cartao">
                    <h2>Concluídas por tipo</h2>
                    <p class="suave pequeno">{{ v.textoPeriodo }}</p>
                    <Barras :itens="porTipo" />
                </section>
                <section v-if="sessao.gerencia" class="cartao">
                    <h2>Concluídas por responsável</h2>
                    <p class="suave pequeno">{{ v.textoPeriodo }}</p>
                    <Barras :itens="porResponsavel" />
                </section>
            </div>
        </div>
    </template>
</template>
