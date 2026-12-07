<!-- Pipeline em LISTA (escolha do dono, 07/12/2026): uma faixa com o funil inteiro no topo e os negócios em linhas,
     numa lista só (sem blocos por etapa). A etapa de cada negócio fica no fim da linha, numa caixinha que a pessoa
     ajusta ali mesmo. A faixa do topo filtra por etapa; os títulos das colunas ordenam.
     <PipelineLista :colunas="colunas" @mover="(op, etapaId) => ..." @ganhar="op => ..." /> -->
<script setup>
import { computed, ref, watch } from 'vue';
import { reais, reaisCurto, iniciais, data } from '@/util/formato.js';

const props = defineProps({
    /** [{ etapa: { id, nome, probabilidade }, oportunidades: [...], total }] de /api/oportunidades/quadro. */
    colunas: { type: Array, required: true },
});
const emit = defineEmits(['mover', 'ganhar', 'perder']);

const POR_VEZ = 50;
const etapaId = ref(null);        // null = todas
const busca = ref('');
const ordem = ref({ campo: 'etapa', desc: false });
const mostrando = ref(POR_VEZ);
watch([etapaId, busca, ordem], () => { mostrando.value = POR_VEZ; }, { deep: true });

const total = computed(() => props.colunas.reduce((s, c) => s + Number(c.total), 0));
const qtd = computed(() => props.colunas.reduce((s, c) => s + c.oportunidades.length, 0));

const sem = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const PEQUENAS = new Set(['de', 'da', 'do', 'das', 'dos', 'e']);
/** Nome que veio TODO EM MAIÚSCULAS de outro sistema fica mais fácil de ler assim; o que já vem normal não muda. */
function legivel(s) {
    const t = String(s || '');
    if (!t || t !== t.toUpperCase()) return t;
    return t.toLowerCase().split(' ').map((p, i) => {
        if (i && PEQUENAS.has(p)) return p;
        if (/^(ltda\.?|s\/?a\.?|me|epp|eireli|spe|s\.a\.)$/.test(p) || /\d/.test(p) || p.length <= 2 || p.includes('/')) return p.toUpperCase();
        return p.charAt(0).toUpperCase() + p.slice(1);
    }).join(' ');
}

const ordemEtapa = computed(() => new Map(props.colunas.map((c, i) => [c.etapa.id, i])));
const linhas = computed(() => {
    const termo = sem(busca.value.trim());
    let l = [];
    for (const c of props.colunas) {
        if (etapaId.value != null && c.etapa.id !== etapaId.value) continue;
        for (const o of c.oportunidades) {
            if (termo && !sem(`${o.titulo} ${o.organizacao?.nome || ''} ${o.produto || ''} ${o.responsavel?.nome || ''}`).includes(termo)) continue;
            l.push(o);
        }
    }
    const { campo, desc } = ordem.value;
    const chave = {
        cliente: o => sem(o.organizacao?.nome || o.titulo), produto: o => sem(o.produto), responsavel: o => sem(o.responsavel?.nome),
        previsao: o => o.previsaoFechamento || '9999', valor: o => Number(o.valor) || 0, etapa: o => ordemEtapa.value.get(o.etapa.id) ?? 0,
    }[campo];
    l = l.map((o, i) => [chave(o), i, o]).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1])).map(x => x[2]);
    return desc ? l.reverse() : l;
});
const somaFiltro = computed(() => linhas.value.reduce((s, o) => s + (Number(o.valor) || 0), 0));
const filtrado = computed(() => etapaId.value != null || !!busca.value.trim());

function ordenar(campo) {
    ordem.value = ordem.value.campo === campo ? { campo, desc: !ordem.value.desc } : { campo, desc: campo === 'valor' };
}
const seta = campo => (ordem.value.campo !== campo ? '' : ordem.value.desc ? ' ↓' : ' ↑');
const ariaOrdem = campo => (ordem.value.campo !== campo ? 'none' : ordem.value.desc ? 'descending' : 'ascending');

/** A caixinha do fim da linha: uma etapa do funil, ou fechar o negócio. */
function escolheu(ev, o) {
    const v = ev.target.value;
    ev.target.value = String(o.etapa.id);   // a linha só muda quando o servidor confirmar (o pai recarrega)
    if (v === 'GANHA') emit('ganhar', o);
    else if (v === 'PERDIDA') emit('perder', o);
    else if (Number(v) !== o.etapa.id) emit('mover', o, Number(v));
}
const CORES = ['#0B5A7A', '#11733A', '#8A5A00', '#4C1D95', '#9B1C1C', '#0B1F3A', '#5B6270'];
const cor = n => CORES[[...String(n || '')].reduce((a, c) => a + c.charCodeAt(0), 0) % CORES.length];
const doisNomes = n => legivel(n).split(' ').slice(0, 2).join(' ');
</script>

<template>
    <!-- O funil inteiro numa faixa: clicar numa etapa mostra só os negócios dela. -->
    <div class="pl-faixa" role="group" aria-label="Filtrar por etapa">
        <button type="button" class="pl-seg pl-todas" :class="{ ativo: etapaId == null }" :aria-pressed="etapaId == null" @click="etapaId = null">
            <b>{{ qtd }}</b><span>Todas as etapas</span><i>{{ reaisCurto(total) }}</i>
        </button>
        <button v-for="c in colunas" :key="c.etapa.id" type="button" class="pl-seg"
                :class="{ ativo: etapaId === c.etapa.id, vazia: !c.oportunidades.length }" :aria-pressed="etapaId === c.etapa.id"
                :title="`${c.etapa.nome}: ${c.oportunidades.length} negócio(s) · ${reais(c.total)} · chance ${c.etapa.probabilidade}%`"
                @click="etapaId = etapaId === c.etapa.id ? null : c.etapa.id">
            <b>{{ c.oportunidades.length }}</b><span>{{ c.etapa.nome }}</span><i>{{ reaisCurto(c.total) }}</i>
        </button>
    </div>

    <section class="cartao pl-lista">
        <div class="pl-barra">
            <input v-model="busca" type="search" class="pl-busca" placeholder="Buscar cliente, produto ou responsável…" aria-label="Buscar no pipeline">
            <span class="suave pequeno" aria-live="polite">
                <template v-if="filtrado">{{ linhas.length }} de {{ qtd }} negócio(s) · {{ reais(somaFiltro) }}</template>
                <template v-else>{{ qtd }} negócio(s)</template>
            </span>
        </div>

        <div v-if="linhas.length" class="tabela-rolagem">
            <table class="pl-tabela">
                <thead><tr>
                    <th :aria-sort="ariaOrdem('cliente')"><button type="button" @click="ordenar('cliente')">Cliente{{ seta('cliente') }}</button></th>
                    <th class="opcional" :aria-sort="ariaOrdem('produto')"><button type="button" @click="ordenar('produto')">Produto{{ seta('produto') }}</button></th>
                    <th class="opcional" :aria-sort="ariaOrdem('responsavel')"><button type="button" @click="ordenar('responsavel')">Responsável{{ seta('responsavel') }}</button></th>
                    <th :aria-sort="ariaOrdem('previsao')"><button type="button" @click="ordenar('previsao')">Previsão{{ seta('previsao') }}</button></th>
                    <th class="num" :aria-sort="ariaOrdem('valor')"><button type="button" @click="ordenar('valor')">Valor{{ seta('valor') }}</button></th>
                    <th :aria-sort="ariaOrdem('etapa')"><button type="button" @click="ordenar('etapa')">Etapa{{ seta('etapa') }}</button></th>
                </tr></thead>
                <tbody>
                    <tr v-for="o in linhas.slice(0, mostrando)" :key="o.id" :data-op="o.id">
                        <td class="pl-cliente">
                            <a :href="'#/oportunidade/' + o.id">{{ legivel(o.organizacao?.nome || o.titulo) }}</a>
                            <div v-if="o.esfriando" class="pl-nota frio">Esfriando · {{ o.diasSemAtividade }} dias sem atividade</div>
                        </td>
                        <td class="opcional"><span v-if="o.produto" class="pl-produto">{{ legivel(o.produto) }}</span><span v-else class="suave">—</span></td>
                        <td class="opcional"><span class="pl-quem"><span class="pl-avatar" :style="{ background: cor(o.responsavel?.nome) }" aria-hidden="true">{{ iniciais(o.responsavel?.nome || '?') }}</span>{{ doisNomes(o.responsavel?.nome) }}</span></td>
                        <td><span v-if="o.previsaoVencida" class="pl-venceu">venceu {{ data(o.previsaoFechamento) }}</span>
                            <template v-else-if="o.previsaoFechamento">{{ data(o.previsaoFechamento) }}</template><span v-else class="suave">—</span></td>
                        <td class="num pl-valor">{{ reais(o.valor) }}</td>
                        <td><select class="pl-etapa" :value="o.etapa.id" :aria-label="'Etapa de ' + (o.organizacao?.nome || o.titulo)" @change="escolheu($event, o)">
                            <optgroup label="Etapa do funil"><option v-for="c in colunas" :key="c.etapa.id" :value="c.etapa.id">{{ c.etapa.nome }}</option></optgroup>
                            <optgroup label="Fechar o negócio"><option value="GANHA">✓ Ganhou</option><option value="PERDIDA">✕ Perdeu…</option></optgroup>
                        </select></td>
                    </tr>
                </tbody>
            </table>
        </div>
        <div v-else class="vazio" style="padding:36px 12px">
            <strong>Nenhum negócio aqui</strong>
            {{ filtrado ? 'Nada bate com o filtro. Limpe a busca ou escolha "Todas as etapas".' : 'Crie um em CRM › Criar oportunidade.' }}
        </div>
        <div v-if="linhas.length > mostrando" class="pl-mais">
            <button class="botao secundario" type="button" @click="mostrando += POR_VEZ">Mostrar mais ({{ Math.min(mostrando, linhas.length) }} de {{ linhas.length }})</button>
        </div>
    </section>
</template>

<style scoped>
.pl-faixa { display: flex; gap: 3px; margin: 4px 0 14px; border-radius: 14px; overflow: hidden; }
.pl-seg { flex: 1 1 0; min-width: 0; text-align: left; border: 0; cursor: pointer; background: var(--superficie); padding: 10px 12px; color: var(--texto);
    border-bottom: 3px solid transparent; font: inherit; }
.pl-seg b { display: block; font: 600 18px Sora, sans-serif; color: var(--titulo); line-height: 1.2; }
.pl-seg span { font-size: 11.5px; line-height: 1.25; color: var(--texto-suave); min-height: 2.5em; margin: 2px 0;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.pl-seg i { display: block; font-style: normal; font-size: 11.5px; font-weight: 600; color: var(--info-texto); }
.pl-seg:hover { background: var(--hover); }
.pl-seg.ativo { border-bottom-color: var(--primaria); background: var(--hover); }
.pl-seg.ativo span { color: var(--titulo); font-weight: 600; }
.pl-seg.vazia b, .pl-seg.vazia i { color: var(--texto-suave); font-weight: 500; }
.pl-todas { flex: 0 0 150px; }

.pl-lista { padding: 6px 0 4px; }
.pl-barra { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 18px 12px; flex-wrap: wrap; }
.pl-busca { flex: 1 1 280px; max-width: 420px; }
/* Lista limpa: sem linhas de divisão entre os negócios; só o realce ao passar o mouse e um respiro entre as linhas. */
.pl-tabela { width: 100%; border-collapse: separate; border-spacing: 0; }
.pl-tabela th, .pl-tabela td { border: 0; padding: 9px 18px; vertical-align: middle; }
.pl-tabela thead th { padding-top: 4px; padding-bottom: 8px; border-bottom: 1px solid var(--linha); }
.pl-tabela th button { border: 0; background: none; padding: 0; cursor: pointer; font: 600 11px Inter, sans-serif; letter-spacing: .05em;
    text-transform: uppercase; color: var(--texto-suave); white-space: nowrap; }
.pl-tabela th button:hover { color: var(--titulo); }
.pl-tabela th.num { text-align: right; }
.pl-tabela tbody tr:hover td { background: var(--hover); }
.pl-tabela tbody tr:first-child td { padding-top: 12px; }
.pl-cliente { width: 36%; }
.pl-cliente a { font-weight: 600; color: var(--titulo); text-decoration: none; }
.pl-cliente a:hover { text-decoration: underline; }
.pl-nota { font-size: 12px; margin-top: 2px; }
.pl-nota.frio { color: var(--info-texto); }
.pl-produto { display: inline-block; font-size: 12px; font-weight: 600; border-radius: 999px; padding: 2px 10px; background: var(--info-fundo); color: var(--info-texto); white-space: nowrap; }
.pl-quem { display: inline-flex; align-items: center; gap: 8px; white-space: nowrap; font-size: 14px; }
.pl-avatar { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 50%; color: #fff; font: 600 10px Inter, sans-serif; flex: none; }
.pl-venceu { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; border-radius: 999px; padding: 2px 10px; background: var(--erro-fundo); color: var(--erro-texto); white-space: nowrap; }
.pl-venceu::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: var(--vermelho); }
.pl-valor { font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; color: var(--titulo); }
.pl-etapa { width: 100%; min-width: 190px; max-width: 260px; padding: 6px 10px; border-radius: 10px; font-size: 13px; font-weight: 500; }
.pl-mais { text-align: center; padding: 14px 0 12px; }
@media (max-width: 860px) {
    .pl-faixa { overflow-x: auto; scroll-snap-type: x proximity; }
    .pl-seg { flex: 0 0 132px; scroll-snap-align: start; }
    .pl-tabela th, .pl-tabela td { padding: 9px 12px; }
    .pl-etapa { min-width: 150px; }
}
</style>
