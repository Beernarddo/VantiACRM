<!-- Pipeline (#/pipeline): lista ou quadro estilo Trello. No quadro, colunas = etapas (o admin cria, renomeia, reordena e exclui) e cartões = negócios (criar, arrastar, ganhar, perder, excluir). (de telas/funil.js)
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
import { useSessao } from '@/lojas/sessao.js';
import { confirmar } from '@/util/modais.js';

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

// ---------- quadro estilo Trello ----------
// Colunas = etapas do funil (o administrador cria, renomeia, reordena arrastando e exclui); cartões = negócios
// (qualquer um cria pela coluna, arrasta, marca ganho/perdido; gestão exclui). Cada coluna rola sozinha.
const sessao = useSessao();
const podeColunas = computed(() => sessao.admin);
const podeExcluirCartao = computed(() => sessao.gerencia);
const etapasLista = () => colunas.value.map(c => c.etapa);

/** Menu aberto: { tipo: 'col' | 'card', id }. Clique fora fecha. */
const menu = ref(null);
const abrirMenu = (tipo, id) => { menu.value = menu.value?.tipo === tipo && menu.value.id === id ? null : { tipo, id }; };
const fecharMenu = () => { menu.value = null; };
onMounted(() => document.addEventListener('click', fecharMenu));
onUnmounted(() => document.removeEventListener('click', fecharMenu));

async function salvarEtapas(lista, ok) {
    movendo = true;
    try {
        await api.put('/api/funil/etapas', lista.map(e => ({ id: e.id ?? null, nome: e.nome, probabilidade: e.probabilidade ?? 0 })));
        if (ok) aviso(ok);
    } catch (err) { aviso(err.message, 'erro'); }
    movendo = false; pendente = false;
    await recarregarAvisando();
}

// Edição no próprio cabeçalho: { id, campo: 'nome' | 'prob' | 'excluir', valor }
const editando = ref(null);
function editar(c, campo) {
    fecharMenu();
    const outra = colunas.value.find(x => x.etapa.id !== c.etapa.id);
    editando.value = { id: c.etapa.id, campo, valor: campo === 'nome' ? c.etapa.nome : campo === 'prob' ? c.etapa.probabilidade : outra?.etapa.id };
}
function confirmarEdicao(c) {
    const ed = editando.value;
    if (!ed || ed.id !== c.etapa.id) return;
    editando.value = null;
    if (ed.campo === 'nome') {
        const nome = String(ed.valor || '').trim();
        if (!nome || nome === c.etapa.nome) return;
        salvarEtapas(etapasLista().map(e => e.id === c.etapa.id ? { ...e, nome } : e), 'Etapa renomeada.');
    } else if (ed.campo === 'prob') {
        const p = Math.max(0, Math.min(100, Math.round(Number(ed.valor) || 0)));
        if (p === c.etapa.probabilidade) return;
        salvarEtapas(etapasLista().map(e => e.id === c.etapa.id ? { ...e, probabilidade: p } : e), 'Chance atualizada.');
    }
}
function moverColuna(c, passo) {
    fecharMenu();
    const l = etapasLista();
    const i = l.findIndex(e => e.id === c.etapa.id), j = i + passo;
    if (j < 0 || j >= l.length) return;
    [l[i], l[j]] = [l[j], l[i]];
    salvarEtapas(l);
}
async function excluirColuna(c) {
    const destino = editando.value?.campo === 'excluir' ? editando.value.valor : null;
    editando.value = null;
    movendo = true;
    try {
        await api.del(`/api/funil/etapas/${c.etapa.id}` + (destino ? '?moverPara=' + destino : ''));
        aviso(`Etapa "${c.etapa.nome}" excluída.`);
    } catch (err) { aviso(err.message, 'erro'); }
    movendo = false; pendente = false;
    await recarregarAvisando();
}
// Nova coluna no fim.
const novaEtapa = ref(null);   // null = botão; string = digitando
function criarColuna() {
    const nome = String(novaEtapa.value || '').trim();
    novaEtapa.value = null;
    if (!nome) return;
    salvarEtapas([...etapasLista(), { id: null, nome, probabilidade: 10 }], `Etapa "${nome}" criada.`);
}
// Arrastar a coluna pelo cabeçalho para reordenar.
const colArrastada = ref(null);
function comecouColuna(e, c) {
    if (!podeColunas.value) return;
    colArrastada.value = c.etapa.id;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', 'coluna:' + c.etapa.id);
}
function soltouColuna(c) {
    const de = colArrastada.value;
    colArrastada.value = null; alvo.value = null;
    if (!de || de === c.etapa.id) return;
    const l = etapasLista();
    const item = l.splice(l.findIndex(e => e.id === de), 1)[0];
    l.splice(l.findIndex(e => e.id === c.etapa.id) + (colunas.value.findIndex(x => x.etapa.id === de) < colunas.value.findIndex(x => x.etapa.id === c.etapa.id) ? 1 : 0), 0, item);
    salvarEtapas(l, 'Ordem das etapas salva.');
}
function sobreColuna(e, c) {
    if (colArrastada.value) { e.preventDefault(); alvo.value = c.etapa.id; return; }
    sobre(e, c);
}
function soltouAqui(c) { if (colArrastada.value) soltouColuna(c); else soltou(c); }

// Cartões: criar, editar, excluir.
async function novoCartao(c) {
    if (await formOportunidade({ etapas: etapasLista(), inicial: { etapaId: c.etapa.id } })) { pendente = false; await recarregarAvisando(); }
}
async function editarCartao(o) {
    fecharMenu();
    if (await formOportunidade({ op: o, etapas: etapasLista() })) { pendente = false; await recarregarAvisando(); }
}
async function excluirCartao(o) {
    fecharMenu();
    if (!await confirmar('Excluir negócio', `Excluir "${o.titulo}"? O histórico e os itens dele somem; não dá para desfazer.`, 'Excluir', true)) return;
    movendo = true;
    try { await api.del('/api/oportunidades/' + o.id); aviso('Negócio excluído.'); }
    catch (err) { aviso(err.message, 'erro'); }
    movendo = false; pendente = false;
    await recarregarAvisando();
}
const vFoco = { mounted: el => { el.focus(); el.select?.(); } };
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
        <span class="so-computador">Arraste os cartões entre as colunas<template v-if="podeColunas">, e as colunas pelo título para reordenar</template>. Use ⋯ para mais opções.</span>
        <span class="so-celular">Deslize para ver as colunas. Toque num cartão para abrir.</span>
    </p>
    <div class="kb">
        <section v-for="c in colunas" :key="c.etapa.id" class="kb-col"
                 :class="{ alvo: alvo === c.etapa.id, 'col-arrastando': colArrastada === c.etapa.id }"
                 :data-etapa="c.etapa.id" :aria-label="c.etapa.nome"
                 @dragover="sobreColuna($event, c)" @dragleave="saiu($event, c)" @drop.prevent="soltouAqui(c)">
            <header class="kb-cab" :draggable="podeColunas && !editando" @dragstart="comecouColuna($event, c)" @dragend="colArrastada = null; alvo = null">
                <div class="kb-linha">
                    <input v-if="editando?.id === c.etapa.id && editando.campo === 'nome'" v-foco v-model="editando.valor" class="kb-input"
                           maxlength="60" @keydown.enter="confirmarEdicao(c)" @keydown.esc="editando = null" @blur="confirmarEdicao(c)">
                    <h3 v-else :title="podeColunas ? 'Clique duas vezes para renomear' : c.etapa.nome" @dblclick="podeColunas && editar(c, 'nome')">{{ c.etapa.nome }}</h3>
                    <span class="kb-qtd">{{ c.oportunidades.length }}</span>
                    <button v-if="podeColunas" type="button" class="kb-mais" aria-label="Opções da etapa" @click.stop="abrirMenu('col', c.etapa.id)">⋯</button>
                </div>
                <div class="kb-total">{{ reaisCurto(c.total) }} · chance
                    <input v-if="editando?.id === c.etapa.id && editando.campo === 'prob'" v-foco v-model="editando.valor" type="number" min="0" max="100"
                           class="kb-input kb-prob" @keydown.enter="confirmarEdicao(c)" @keydown.esc="editando = null" @blur="confirmarEdicao(c)">
                    <template v-else>{{ c.etapa.probabilidade }}%</template>
                </div>
                <div v-if="menu?.tipo === 'col' && menu.id === c.etapa.id" class="kb-menu" @click.stop>
                    <button type="button" @click="editar(c, 'nome')">Renomear</button>
                    <button type="button" @click="editar(c, 'prob')">Mudar a chance (%)</button>
                    <button type="button" @click="moverColuna(c, -1)" :disabled="colunas[0].etapa.id === c.etapa.id">← Mover para a esquerda</button>
                    <button type="button" @click="moverColuna(c, 1)" :disabled="colunas[colunas.length - 1].etapa.id === c.etapa.id">Mover para a direita →</button>
                    <button type="button" @click="novoCartao(c); fecharMenu()">+ Adicionar cartão</button>
                    <button type="button" class="perigo" :disabled="colunas.length <= 1" @click="editar(c, 'excluir')">Excluir etapa…</button>
                </div>
                <div v-if="editando?.id === c.etapa.id && editando.campo === 'excluir'" class="kb-excluir" @click.stop>
                    <p>Excluir <b>{{ c.etapa.nome }}</b>. Os negócios dela (inclusive os fechados) vão para:</p>
                    <select v-model="editando.valor">
                        <option v-for="x in colunas.filter(x => x.etapa.id !== c.etapa.id)" :key="x.etapa.id" :value="x.etapa.id">{{ x.etapa.nome }}</option>
                    </select>
                    <div class="kb-botoes">
                        <button type="button" class="botao perigo pequeno" @click="excluirColuna(c)">Excluir</button>
                        <button type="button" class="botao secundario pequeno" @click="editando = null">Cancelar</button>
                    </div>
                </div>
            </header>
            <div class="kb-cartoes">
                <a v-for="o in c.oportunidades" :key="o.id" class="kb-cartao"
                   :class="{ esfriando: o.esfriando, arrastando: arrastado?.id === o.id }"
                   :href="'#/oportunidade/' + o.id" draggable="true" :data-op="o.id"
                   @dragstart.stop="comecou($event, o)" @dragend="terminou">
                    <button type="button" class="kb-mais kb-mais-cartao" aria-label="Opções do negócio" @click.prevent.stop="abrirMenu('card', o.id)">⋯</button>
                    <div class="titulo">{{ o.titulo }}</div>
                    <div v-if="o.organizacao && !o.titulo.toLowerCase().includes(o.organizacao.nome.toLowerCase())" class="org">{{ o.organizacao.nome }}</div>
                    <div class="rodape">
                        <span class="valor">{{ reaisCurto(o.valor) }}</span>
                        <span class="avatar" :title="o.responsavel.nome">{{ iniciais(o.responsavel.nome) }}</span>
                    </div>
                    <div v-if="o.previsaoVencida" class="aviso-cartao vermelho">Previsão vencida ({{ data(o.previsaoFechamento) }})</div>
                    <div v-if="o.esfriando" class="aviso-cartao frio">Esfriando · {{ o.diasSemAtividade }} dias sem atividade</div>
                    <div v-else-if="!o.previsaoVencida && parada(o) >= 14" class="aviso-cartao">Parada há {{ parada(o) }} dias nesta etapa</div>
                    <div v-if="menu?.tipo === 'card' && menu.id === o.id" class="kb-menu kb-menu-cartao" @click.prevent.stop>
                        <button type="button" @click="editarCartao(o)">Editar</button>
                        <button type="button" @click="fecharMenu(); ganhar(o)">✔ Ganhou</button>
                        <button type="button" @click="fecharMenu(); perder(o)">✖ Perdeu</button>
                        <button v-if="podeExcluirCartao" type="button" class="perigo" @click="excluirCartao(o)">Excluir negócio</button>
                    </div>
                </a>
            </div>
            <button type="button" class="kb-add" @click="novoCartao(c)">+ Adicionar cartão</button>
        </section>
        <section v-if="podeColunas" class="kb-col kb-nova">
            <form v-if="novaEtapa !== null" @submit.prevent="criarColuna">
                <input v-foco v-model="novaEtapa" class="kb-input" maxlength="60" placeholder="Nome da etapa" @keydown.esc="novaEtapa = null">
                <div class="kb-botoes">
                    <button class="botao pequeno">Criar etapa</button>
                    <button type="button" class="botao secundario pequeno" @click="novaEtapa = null">Cancelar</button>
                </div>
            </form>
            <button v-else type="button" class="kb-add" @click="novaEtapa = ''">+ Adicionar etapa</button>
        </section>
    </div>
    </template>
</template>

<style scoped>
/* Quadro estilo Trello: rola na horizontal, cada coluna rola na vertical; a barra de rolagem fica sempre à vista
   porque o quadro tem a altura da janela. */
.kb { display: flex; gap: 12px; align-items: flex-start; overflow-x: auto; height: calc(100vh - 220px); min-height: 360px; padding-bottom: 10px; }
.kb-col { flex: 0 0 272px; max-height: 100%; display: flex; flex-direction: column; background: var(--coluna); border-radius: 14px; position: relative; }
.kb-col.alvo { outline: 2px dashed var(--primaria); outline-offset: -2px; }
.kb-col.col-arrastando { opacity: .45; }
.kb-cab { padding: 10px 10px 6px 12px; position: relative; }
.kb-cab[draggable="true"] { cursor: grab; }
.kb-linha { display: flex; align-items: center; gap: 6px; }
.kb-linha h3 { margin: 0; font-size: 14px; flex: 1; min-width: 0; overflow-wrap: anywhere; color: var(--titulo); }
.kb-qtd { font-size: 12px; font-weight: 700; color: var(--texto-suave); background: var(--superficie); border-radius: 999px; padding: 1px 8px; }
.kb-total { font-size: 12px; color: var(--texto-suave); margin-top: 2px; }
.kb-mais { border: 0; background: none; cursor: pointer; color: var(--texto-suave); font-size: 18px; line-height: 1; padding: 2px 6px; border-radius: 6px; }
.kb-mais:hover { background: var(--hover, rgba(0,0,0,.06)); color: var(--titulo); }
.kb-input { width: 100%; font: 600 14px Inter, sans-serif; padding: 4px 6px; border: 2px solid var(--foco); border-radius: 6px; background: var(--superficie); color: var(--titulo); }
.kb-prob { width: 64px; font-size: 12px; padding: 1px 4px; }
.kb-menu { position: absolute; z-index: 30; right: 8px; top: 34px; min-width: 210px; background: var(--superficie); border: 1px solid var(--linha);
    border-radius: 10px; box-shadow: 0 8px 24px rgba(0,0,0,.16); padding: 6px; display: flex; flex-direction: column; }
.kb-menu button { text-align: left; border: 0; background: none; padding: 7px 10px; border-radius: 6px; cursor: pointer; font: 500 13px Inter, sans-serif; color: var(--texto); }
.kb-menu button:hover:not(:disabled) { background: var(--nevoa, var(--coluna)); }
.kb-menu button:disabled { opacity: .4; cursor: default; }
.kb-menu button.perigo { color: var(--vermelho); }
.kb-excluir { margin-top: 8px; background: var(--superficie); border: 1px solid var(--linha); border-radius: 10px; padding: 10px; font-size: 13px; cursor: default; }
.kb-excluir p { margin: 0 0 6px; }
.kb-excluir select { width: 100%; }
.kb-botoes { display: flex; gap: 6px; margin-top: 8px; }
.kb-cartoes { padding: 2px 8px 4px; display: flex; flex-direction: column; gap: 8px; overflow-y: auto; min-height: 8px; }
.kb-cartao { position: relative; display: block; background: var(--superficie); border: 1px solid var(--linha); border-radius: 10px; padding: 9px 10px;
    color: var(--texto); text-decoration: none; box-shadow: 0 1px 0 rgba(9,30,66,.12); cursor: pointer; }
.kb-cartao:hover { border-color: var(--borda-hover); }
.kb-cartao.arrastando { opacity: .4; }
.kb-cartao.esfriando { border-left: 3px solid var(--info-texto); }
.kb-cartao .titulo { font-weight: 600; font-size: 13px; line-height: 1.35; color: var(--titulo); padding-right: 22px; overflow-wrap: anywhere; }
.kb-cartao .org { font-size: 12px; color: var(--texto-suave); margin-top: 2px; }
.kb-cartao .rodape { display: flex; justify-content: space-between; align-items: center; margin-top: 6px; font-size: 13px; }
.kb-cartao .valor { font-weight: 600; font-variant-numeric: tabular-nums; }
.kb-cartao .avatar { width: 22px; height: 22px; font-size: 10px; }
.kb-cartao .aviso-cartao { font-size: 11px; margin-top: 4px; }
.kb-mais-cartao { position: absolute; top: 4px; right: 4px; opacity: 0; font-size: 16px; }
.kb-cartao:hover .kb-mais-cartao, .kb-mais-cartao:focus { opacity: 1; }
.kb-menu-cartao { top: 28px; right: 4px; }
.kb-add { margin: 4px 8px 8px; border: 0; background: none; text-align: left; padding: 8px 10px; border-radius: 8px; cursor: pointer;
    font: 600 13px Inter, sans-serif; color: var(--texto-suave); }
.kb-add:hover { background: var(--hover, rgba(0,0,0,.06)); color: var(--titulo); }
.kb-nova { background: transparent; border: 2px dashed var(--linha); padding: 0; }
.kb-nova form { padding: 10px; }
.kb-nova .kb-add { margin: 4px; }
@media (max-width: 860px) {
    .kb { height: auto; scroll-snap-type: x mandatory; }
    .kb-col { flex-basis: 85vw; scroll-snap-align: start; max-height: none; }
    .kb-mais-cartao { opacity: 1; }
}
</style>
