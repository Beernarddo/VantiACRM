<!-- Pipeline (#/pipeline): quadro do funil (kanban). Arraste o cartão para mudar de etapa. (de telas/funil.js)
     Tempo real: quando chega um evento `oportunidade.*`, o quadro é relido com atraso (~1,5 s); se alguém está
     arrastando um cartão (ou a troca de etapa está indo ao servidor), a releitura espera soltar. -->
<script>
// Sobrevive entre visitas à tela (no antigo, `let filtroResp` no topo do módulo).
const lembrado = { resp: null };
</script>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { aoEvento } from '@/tempo-real.js';
import { aviso } from '@/util/aviso.js';
import { reais, reaisCurto, iniciais, data, diasDesde } from '@/util/formato.js';
import { formOportunidade } from '@/util/formularios.js';
import FiltroResponsavel from '@/componentes/FiltroResponsavel.vue';
import PipelineLista from './partes/PipelineLista.vue';

defineProps({ params: { type: Array, default: () => [] } });

const resp = ref(lembrado.resp);
/** Cartão sendo arrastado (a oportunidade) e a coluna sob o ponteiro (id da etapa). */
const arrastado = ref(null);
const alvo = ref(null);

// ---------- tempo real ----------
let relogio = null;
let pendente = false;   // chegou evento enquanto arrastava: recarrega ao soltar
let movendo = false;    // a troca de etapa está indo ao servidor (ou a edição que ela abriu está na tela)
let pararEventos = null;

function agendarRecarga() {
    clearTimeout(relogio);
    relogio = setTimeout(() => {
        if (arrastado.value || movendo) { pendente = true; return; }
        recarregar().catch(() => { });
    }, 1500);
}
/** Soltou o cartão (ou a troca terminou): faz a releitura que ficou esperando. */
function retomar() {
    if (pendente && !arrastado.value && !movendo) { pendente = false; agendarRecarga(); }
}
onMounted(() => { pararEventos = aoEvento('oportunidade.*', agendarRecarga); });
onUnmounted(() => { pararEventos?.(); clearTimeout(relogio); });

// ---------- dados ----------
const buscar = () => api.get('/api/oportunidades/quadro' + (resp.value ? '?responsavelId=' + resp.value : ''));
const colunas = ref(await buscar());
async function recarregar() {
    colunas.value = await buscar();
}
const recarregarAvisando = () => recarregar().catch(e => aviso(e.message, 'erro'));

const total = computed(() => colunas.value.reduce((s, c) => s + Number(c.total), 0));
const qtd = computed(() => colunas.value.reduce((s, c) => s + c.oportunidades.length, 0));

function filtrar(v) {
    lembrado.resp = v;
    recarregarAvisando();
}

// ---------- arrastar e soltar ----------
function comecou(e, o) {
    arrastado.value = o;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', String(o.id));
}
function terminou() {
    arrastado.value = null;
    alvo.value = null;
    retomar();
}
function sobre(e, c) {
    if (!arrastado.value) return;
    e.preventDefault();
    alvo.value = c.etapa.id;
}
function saiu(e, c) {
    if (!e.currentTarget.contains(e.relatedTarget) && alvo.value === c.etapa.id) alvo.value = null;
}

async function soltou(c) {
    const o = arrastado.value;
    arrastado.value = null;
    alvo.value = null;
    if (!o || o.etapa.id === c.etapa.id) { retomar(); return; }
    const origem = colunas.value.find(x => x.oportunidades.some(y => y.id === o.id));
    const etapas = colunas.value.map(x => x.etapa);
    const etapaId = Number(c.etapa.id);
    const tirar = () => {
        for (const x of colunas.value) { const i = x.oportunidades.findIndex(y => y.id === o.id); if (i >= 0) x.oportunidades.splice(i, 1); }
    };
    // Move já, sem esperar o servidor.
    tirar();
    c.oportunidades.unshift(o);
    movendo = true;
    let recarrega = false;
    try {
        await api.post(`/api/oportunidades/${o.id}/etapa`, { etapaId });
        aviso('Etapa atualizada.');
        recarrega = true;   // recalcula totais
    } catch (err) {
        tirar();
        origem?.oportunidades.unshift(o);
        aviso(err.message, 'erro');
        // Faltam campos obrigatórios da etapa: abre a edição já com a etapa nova escolhida.
        if (err.status === 422 && await formOportunidade({ op: o, etapas, inicial: { etapaId } })) recarrega = true;
    }
    movendo = false;
    if (recarrega) { pendente = false; await recarregarAvisando(); }
    retomar();
}

const parada = o => diasDesde(o.etapaDesde);

// ---------- lista ou quadro ----------
// A lista é o padrão (escolha do dono, 07/12/2026): com muitas etapas o quadro não cabe na tela. Quem prefere
// arrastar cartões troca para o quadro, e a escolha fica lembrada neste navegador.
const CHAVE_VISAO = 'vantia:pipeline:visao';
function lerVisao() { try { return localStorage.getItem(CHAVE_VISAO) === 'quadro' ? 'quadro' : 'lista'; } catch { return 'lista'; } }
const visao = ref(lerVisao());
function trocarVisao(v) {
    visao.value = v;
    try { localStorage.setItem(CHAVE_VISAO, v); } catch { /* sem armazenamento: vale só nesta visita */ }
    if (v === 'quadro') setTimeout(medir, 0);
}
/** Troca de etapa pela caixinha da lista. Mesma regra do arrastar: faltou campo obrigatório, abre a edição. */
async function moverPara(o, etapaId) {
    movendo = true;
    try {
        await api.post(`/api/oportunidades/${o.id}/etapa`, { etapaId });
        aviso('Etapa atualizada.');
    } catch (err) {
        aviso(err.message, 'erro');
        if (err.status === 422) await formOportunidade({ op: o, etapas: colunas.value.map(x => x.etapa), inicial: { etapaId } });
    }
    movendo = false; pendente = false;
    await recarregarAvisando();
}
async function ganhar(o) {
    movendo = true;
    try { await api.post(`/api/oportunidades/${o.id}/ganhar`); aviso('Negócio marcado como ganho.'); }
    catch (err) { aviso(err.message, 'erro'); }
    movendo = false; pendente = false;
    await recarregarAvisando();
}
/** Perder pede o motivo: isso é feito na ficha do negócio. */
function perder(o) { location.hash = '#/oportunidade/' + o.id; aviso('Na ficha, clique em "Perdeu" e escolha o motivo.'); }

// ---------- funil com muitas etapas ----------
const quadro = ref(null);
/** Mais de 5 etapas não cabem lado a lado: liga a trilha, as setas e as colunas de largura fixa. */
const muitas = computed(() => colunas.value.length > 5);
function irPara(etapaId) {
    quadro.value?.querySelector(`[data-etapa="${etapaId}"]`)?.scrollIntoView({ behavior: 'smooth', inline: 'start', block: 'nearest' });
}
function rolar(sentido) {
    const q = quadro.value;
    if (q) q.scrollBy({ left: sentido * Math.max(280, q.clientWidth - 280), behavior: 'smooth' });
}
/** Quais etapas estão à vista agora e quantas ficaram escondidas de cada lado (a trilha e as setas mostram isso). */
const aVista = ref(new Set());
const escondidas = ref({ antes: 0, depois: 0 });
function medir() {
    const q = quadro.value;
    if (!q) return;
    const caixa = q.getBoundingClientRect();
    const vistas = new Set();
    let antes = 0, depois = 0;
    for (const col of q.querySelectorAll('[data-etapa]')) {
        const r = col.getBoundingClientRect();
        const meio = r.left + r.width / 2;
        if (meio < caixa.left) antes++;
        else if (meio > caixa.right) depois++;
        else vistas.add(Number(col.dataset.etapa));
    }
    aVista.value = vistas;
    escondidas.value = { antes, depois };
    largura.value = q.scrollWidth;
    if (barra.value && Math.abs(barra.value.scrollLeft - q.scrollLeft) > 1) barra.value.scrollLeft = q.scrollLeft;
}
/** Barra de rolagem do topo: espelha a largura e a posição do quadro, nos dois sentidos. */
const barra = ref(null);
const largura = ref(0);
function daBarra() {
    const q = quadro.value;
    if (q && barra.value && Math.abs(q.scrollLeft - barra.value.scrollLeft) > 1) q.scrollLeft = barra.value.scrollLeft;
}
/** Com muitas etapas, cada coluna mostra só os primeiros cartões; "ver mais" abre o resto daquela coluna. */
const LIMITE = 8;
const abertas = ref(new Set());
const visiveis = c => (muitas.value && !abertas.value.has(c.etapa.id) ? c.oportunidades.slice(0, LIMITE) : c.oportunidades);
function abrirColuna(id) { abertas.value = new Set([...abertas.value, id]); }
/** O título costuma ser "produto - empresa": aí o nome da empresa embaixo só repete e ocupa espaço. */
const repetido = o => muitas.value && o.titulo.toLowerCase().includes(o.organizacao.nome.toLowerCase());
onMounted(() => { medir(); window.addEventListener('resize', medir); });
onUnmounted(() => window.removeEventListener('resize', medir));
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Pipeline</h1>
            <p class="suave">{{ qtd }} oportunidade(s) aberta(s) · {{ reais(total) }}</p>
        </div>
        <div class="barra-filtros" style="margin:0">
            <div class="abas-pilula" role="group" aria-label="Como ver o pipeline" style="margin:0">
                <button type="button" :aria-selected="visao === 'lista'" :aria-pressed="visao === 'lista'" @click="trocarVisao('lista')">Lista</button>
                <button type="button" :aria-selected="visao === 'quadro'" :aria-pressed="visao === 'quadro'" @click="trocarVisao('quadro')">Quadro</button>
            </div>
            <FiltroResponsavel v-model="resp" @update:model-value="filtrar" />
        </div>
    </div>
    <PipelineLista v-if="visao === 'lista'" :colunas="colunas" @mover="moverPara" @ganhar="ganhar" @perder="perder" />
    <template v-else>
    <p class="suave pequeno" style="margin-top:-12px">
        <span class="so-computador">Arraste um cartão para outra coluna para mudar a etapa. Para criar, use <a href="#/crm/criar-oportunidade">CRM › Criar oportunidade</a>.</span>
        <span class="so-celular">Deslize para ver as etapas. Toque num cartão para abrir e mudar a etapa.</span>
    </p>
    <!-- Funil com muitas etapas não cabe na tela: a trilha mostra TODAS as etapas de uma vez (com a quantidade)
         e leva até a coluna; as setas rolam o quadro. Sem isso as últimas colunas ficavam escondidas à direita. -->
    <div v-if="muitas" class="fx-topo so-computador">
    <nav class="fx-trilha" aria-label="Etapas do funil">
        <button class="fx-seta" type="button" :disabled="!escondidas.antes" @click="rolar(-1)"
                :aria-label="`Ver ${escondidas.antes} etapa(s) anteriores`"><span aria-hidden="true">‹</span>{{ escondidas.antes || '' }}</button>
        <div class="fx-etapas">
            <button v-for="c in colunas" :key="c.etapa.id" type="button" class="fx-etapa"
                    :class="{ vazia: !c.oportunidades.length, 'a-vista': aVista.has(c.etapa.id) }"
                    :title="`${c.etapa.nome}: ${c.oportunidades.length} oportunidade(s) · ${reaisCurto(c.total)}`" @click="irPara(c.etapa.id)">
                <span>{{ c.etapa.nome }}</span><b>{{ c.oportunidades.length }}</b>
            </button>
        </div>
        <button class="fx-seta" type="button" :disabled="!escondidas.depois" @click="rolar(1)"
                :aria-label="`Ver mais ${escondidas.depois} etapa(s)`">{{ escondidas.depois ? 'mais ' + escondidas.depois : '' }}<span aria-hidden="true">›</span></button>
    </nav>
    <!-- A barra de rolagem do quadro fica AQUI, no topo e sempre à vista (a do próprio quadro ficava lá embaixo, fora da tela). -->
    <div ref="barra" class="fx-barra" aria-hidden="true" @scroll.passive="daBarra"><div :style="{ width: largura + 'px' }"></div></div>
    </div>
    <div class="fx-caixa" :class="{ muitas }">
    <div ref="quadro" class="quadro" :class="{ muitas }" @scroll.passive="medir">
        <section v-for="c in colunas" :key="c.etapa.id" class="coluna" :class="{ alvo: alvo === c.etapa.id, vazia: !c.oportunidades.length }"
                 :data-etapa="c.etapa.id" :aria-label="c.etapa.nome"
                 @dragover="sobre($event, c)" @dragleave="saiu($event, c)" @drop.prevent="soltou(c)">
            <header>
                <h3><span>{{ c.etapa.nome }}</span><span class="suave">{{ c.oportunidades.length }}</span></h3>
                <div class="total">{{ reaisCurto(c.total) }} · chance {{ c.etapa.probabilidade }}%</div>
            </header>
            <div class="cartoes">
                <a v-for="o in visiveis(c)" :key="o.id" class="cartao-op"
                   :class="{ esfriando: o.esfriando, arrastando: arrastado?.id === o.id }"
                   :href="'#/oportunidade/' + o.id" draggable="true" :data-op="o.id" :data-etapa-atual="o.etapa.id"
                   @dragstart="comecou($event, o)" @dragend="terminou">
                    <div class="titulo">{{ o.titulo }}</div>
                    <div v-if="o.organizacao && !repetido(o)" class="org">{{ o.organizacao.nome }}</div>
                    <div class="rodape">
                        <span class="valor">{{ reaisCurto(o.valor) }}</span>
                        <span class="avatar" :title="o.responsavel.nome">{{ iniciais(o.responsavel.nome) }}</span>
                    </div>
                    <div v-if="o.previsaoVencida" class="aviso-cartao vermelho">Previsão vencida ({{ data(o.previsaoFechamento) }})</div>
                    <div v-if="o.esfriando" class="aviso-cartao frio">Esfriando · {{ o.diasSemAtividade }} dias sem atividade</div>
                    <div v-else-if="!o.previsaoVencida && parada(o) >= 14" class="aviso-cartao">Parada há {{ parada(o) }} dias nesta etapa</div>
                </a>
                <button v-if="visiveis(c).length < c.oportunidades.length" class="fx-mais" type="button" @click="abrirColuna(c.etapa.id)">
                    Ver mais {{ c.oportunidades.length - visiveis(c).length }}</button>
            </div>
        </section>
    </div>
    </div>
    </template>
</template>
