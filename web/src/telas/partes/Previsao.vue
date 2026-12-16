<!-- Visão Geral > Previsão (#/visao-geral/previsao): forecast do mês por vendedor. O vendedor classifica cada
     oportunidade (Compromisso, Melhor caso, Pipeline, Fora da previsão); previsão = ganho + compromisso. O gestor
     pode ajustar o número de cada vendedor, e o ajuste vale no total. (de telas/previsao.js)

     Sub-tela desenhada pela Visão Geral. As abas da Visão Geral entram no <slot> (no antigo vinham prontas no
     terceiro argumento `abas`), entre o cabeçalho e os indicadores:

         <Previsao :params="params.slice(1)"><AbasDaVisaoGeral aba="previsao" /></Previsao> -->
<script>
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
// Sobrevive entre visitas (no antigo, `const estado` no topo do módulo).
// vencidas: inclui as abertas com previsão em meses anteriores (padrão: só o mês). cat: filtro da lista por categoria.
const estado = { mes: mesAtual(), resp: null, vencidas: false, cat: '' };
</script>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import { reais, data } from '@/util/formato.js';
import FiltroResponsavel from '@/componentes/FiltroResponsavel.vue';
import FormAjustePrevisao from './FormAjustePrevisao.vue';

defineProps({ params: { type: Array, default: () => [] } });

const CATEGORIAS = { COMPROMISSO: 'Compromisso', MELHOR_CASO: 'Melhor caso', PIPELINE: 'Pipeline', OMITIDA: 'Fora da previsão' };
const nomeMes = m => { const [a, n] = m.split('-').map(Number); return new Date(a, n - 1, 1).toLocaleDateString('pt-BR', { month: 'long', year: 'numeric' }); };
const somar = (m, n) => { const [a, x] = m.split('-').map(Number); const d = new Date(a, x - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const pct = v => (v == null ? '—' : v + '%');

const resp = ref(estado.resp);
const buscar = () => api.get(`/api/previsao?mes=${estado.mes}${estado.resp ? '&responsavelId=' + estado.resp : ''}${estado.vencidas ? '&vencidas=true' : ''}`);
const p = ref(await buscar());
/** Muda a cada releitura: os <select> de categoria são refeitos e voltam a mostrar o que o servidor tem. */
const vez = ref(0);
async function recarregar() {
    try { p.value = await buscar(); } catch (e) { aviso(e.message, 'erro'); }
    vez.value++;
}
const t = computed(() => p.value.total);
const esteMes = computed(() => p.value.mes === mesAtual());

function filtrar(v) { estado.resp = v; recarregar(); }
const vencidas = ref(estado.vencidas);
const cat = ref(estado.cat);
function verVencidas(v) { estado.vencidas = vencidas.value = v; recarregar(); }
watch(cat, v => { estado.cat = v; });
const lista = computed(() => cat.value ? p.value.oportunidades.filter(o => o.categoria === cat.value) : p.value.oportunidades);
function mudarMes(n) {
    estado.mes = n === 0 ? mesAtual() : somar(estado.mes, n);
    recarregar();
}
async function mudarCategoria(o, ev) {
    // "Realizada" = venda fechada: marca a oportunidade como GANHA. Ela sai da previsão (lista e compromisso)
    // e passa a contar em "Já ganho" e nas Metas do mês.
    if (ev.target.value === 'REALIZADA') {
        const ok = await confirmar('Venda realizada?', `"${o.titulo}" será marcada como ganha (${reais(o.valor)}): sai da previsão e passa a contar em "Já ganho" e nas Metas deste mês.`, 'Marcar como ganha');
        if (ok) {
            try { await api.post(`/api/oportunidades/${o.id}/ganhar`); aviso('Venda realizada: agora conta nas metas.'); }
            catch (e) { aviso(e.message, 'erro'); }
        }
        recarregar();
        return;
    }
    try { await api.put(`/api/oportunidades/${o.id}/categoria`, { categoria: ev.target.value }); aviso('Categoria atualizada.'); }
    catch (e) { aviso(e.message, 'erro'); }
    recarregar();
}
async function ajustar(l) {
    if (await abrirModal(FormAjustePrevisao, { mes: p.value.mes, linha: l })) recarregar();
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Visão Geral</h1>
            <p class="suave">Previsão de vendas de <strong>{{ nomeMes(p.mes) }}</strong>: o que já foi ganho mais o que cada vendedor se compromete a fechar.</p></div>
        <div class="barra-filtros" style="margin:0">
            <div class="periodo" role="group" aria-label="Mês">
                <button type="button" data-mes="-1" aria-label="Mês anterior" @click="mudarMes(-1)">‹</button>
                <button type="button" data-mes="0" :aria-pressed="esteMes" @click="mudarMes(0)">Este mês</button>
                <button type="button" data-mes="1" aria-label="Próximo mês" @click="mudarMes(1)">›</button>
            </div>
            <FiltroResponsavel v-model="resp" @update:model-value="filtrar" />
        </div>
    </div>
    <slot />
    <div class="indicadores">
        <div class="cartao indicador"><div class="rotulo-ind">Previsão</div><div class="valor">{{ reais(t.previsaoFinal) }}</div>
            <div class="detalhe">{{ t.meta ? pct(t.pctMeta) + ' da meta de ' + reais(t.meta) : 'sem meta cadastrada' }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Já ganho</div><div class="valor">{{ reais(t.ganho) }}</div><div class="detalhe">vendas fechadas no mês</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Compromisso</div><div class="valor">{{ reais(t.compromisso) }}</div><div class="detalhe">o vendedor garante</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Melhor caso</div><div class="valor">{{ reais(Number(t.previsao) + Number(t.melhorCaso)) }}</div>
            <div class="detalhe">se o "melhor caso" também fechar</div></div>
    </div>
    <section class="cartao" style="padding:8px 12px">
        <div class="tabela-rolagem"><table class="tabela-previsao">
            <thead><tr><th>Vendedor</th><th class="num">Meta</th><th class="num">Ganho</th><th class="num">Compromisso</th>
                <th class="num opcional">Melhor caso</th><th class="num opcional">Pipeline</th><th class="num">Previsão</th><th class="num">% meta</th>
                <th v-if="p.podeAjustar"></th></tr></thead>
            <tbody>
                <tr v-for="l in p.vendedores" :key="l.vendedor.id">
                    <td><strong>{{ l.vendedor.nome }}</strong><div class="suave pequeno">{{ l.abertas }} oportunidade(s) no mês</div></td>
                    <td class="num"><template v-if="l.meta != null">{{ reais(l.meta) }}</template><span v-else class="suave">—</span></td>
                    <td class="num">{{ reais(l.ganho) }}</td><td class="num">{{ reais(l.compromisso) }}</td>
                    <td class="num opcional">{{ reais(l.melhorCaso) }}</td><td class="num opcional">{{ reais(l.pipeline) }}</td>
                    <td class="num"><strong>{{ reais(l.previsaoFinal) }}</strong>
                        <div v-if="l.ajuste != null" class="pequeno ajuste" :title="l.observacaoAjuste || ''">ajustado por {{ l.ajustadoPor?.nome || 'gestor' }} · calculado {{ reais(l.previsao) }}</div></td>
                    <td class="num">{{ pct(l.pctMeta) }}</td>
                    <td v-if="p.podeAjustar"><button class="botao secundario mini" type="button" :data-ajustar="l.vendedor.id" @click="ajustar(l)">Ajustar</button></td>
                </tr>
                <tr class="total"><td>Total</td><td class="num">{{ t.meta != null ? reais(t.meta) : '—' }}</td><td class="num">{{ reais(t.ganho) }}</td>
                    <td class="num">{{ reais(t.compromisso) }}</td><td class="num opcional">{{ reais(t.melhorCaso) }}</td><td class="num opcional">{{ reais(t.pipeline) }}</td>
                    <td class="num">{{ reais(t.previsaoFinal) }}</td><td class="num">{{ pct(t.pctMeta) }}</td><td v-if="p.podeAjustar"></td></tr>
            </tbody>
        </table></div>
        <p class="suave pequeno" style="margin:8px 12px">Previsão = ganho no mês + compromisso. Contam as oportunidades abertas com previsão de fechamento no mês{{ esteMes && vencidas ? ' e as vencidas de meses anteriores' : '' }}.
            <template v-if="esteMes && p.vencidas && !vencidas"><strong>{{ p.vencidas }}</strong> aberta(s) com previsão vencida em meses anteriores ficaram de fora (veja em "Vencidas" abaixo).</template>
            <template v-if="p.semPrevisao"><strong>{{ p.semPrevisao }}</strong> oportunidade(s) aberta(s) estão sem data de previsão e não entram.</template></p>
    </section>
    <section class="cartao">
        <div class="cabecalho" style="margin-bottom:8px">
            <h2 style="margin:0">Oportunidades {{ vencidas && esteMes ? 'do mês e vencidas' : 'de ' + nomeMes(p.mes) }} <span class="suave pequeno">{{ lista.length }}</span></h2>
            <div class="barra-filtros" style="margin:0">
                <div v-if="esteMes" class="chips" role="group" aria-label="Período da lista">
                    <button type="button" class="chip" :class="{ ativo: !vencidas }" :aria-pressed="!vencidas" @click="verVencidas(false)">Só este mês</button>
                    <button type="button" class="chip" :class="{ ativo: vencidas }" :aria-pressed="vencidas" @click="verVencidas(true)">Incluir vencidas <span class="contagem">{{ p.vencidas }}</span></button>
                </div>
                <label class="filtro-inline"><span class="suave pequeno">Categoria</span>
                    <select v-model="cat" data-f-cat><option value="">Todas</option>
                        <option v-for="(n, k) in CATEGORIAS" :key="k" :value="k">{{ n }}</option></select></label>
            </div>
        </div>
        <p v-if="!esteMes" class="suave pequeno" style="margin-top:0">Use ‹ › no topo para ver outros meses.</p>
        <div v-if="lista.length" class="tabela-rolagem"><table>
            <thead><tr><th>Oportunidade</th><th class="opcional">Responsável</th><th>Previsão</th><th class="num">Valor</th><th>Categoria</th></tr></thead>
            <tbody><tr v-for="o in lista" :key="o.id + ':' + vez">
                <td><a :href="'#/oportunidade/' + o.id">{{ o.titulo }}</a><div class="suave pequeno">{{ o.organizacao ? o.organizacao.nome + ' · ' : '' }}{{ o.etapa.nome }}</div></td>
                <td class="opcional">{{ o.responsavel.nome }}</td>
                <td :class="{ atrasada: o.previsaoVencida }">{{ data(o.previsaoFechamento) }}</td>
                <td class="num">{{ reais(o.valor) }}</td>
                <td><select :data-cat="o.id" :aria-label="'Categoria de ' + o.titulo" :class="'cat-' + o.categoria" @change="mudarCategoria(o, $event)">
                    <option v-for="(n, k) in CATEGORIAS" :key="k" :value="k" :selected="k === o.categoria">{{ n }}</option>
                    <option value="REALIZADA">✔ Realizada (venda ganha)</option></select></td>
            </tr></tbody></table></div>
        <p v-else class="suave">Nenhuma oportunidade aberta{{ cat ? ' nesta categoria' : '' }} com previsão de fechamento neste mês.</p>
    </section>
</template>
