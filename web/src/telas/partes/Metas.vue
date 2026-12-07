<!-- Visão Geral > Metas: meta do mês por pessoa (valor e quantidade) e ranking do realizado. (de telas/metas.js) -->
<script>
// Mês aberto, lembrado enquanto a aba está aberta (o antigo `estado` do módulo).
const lembrado = { mes: null };
</script>

<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { reais } from '@/util/formato.js';
import { abrirModal } from '@/util/modais.js';
import BarraMeta from './BarraMeta.vue';
import FormMetas from './FormMetas.vue';
import { nomeMes } from './metas.js';

defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();

const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const somar = (m, d) => { const [a, n] = m.split('-').map(Number); const x = new Date(a, n - 1 + d, 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}`; };
const MEDALHA = { 1: '🥇', 2: '🥈', 3: '🥉' };

lembrado.mes = lembrado.mes || mesAtual();
const r = ref(await api.get('/api/metas?mes=' + lembrado.mes));
async function recarregar() {
    try { r.value = await api.get('/api/metas?mes=' + lembrado.mes); } catch (e) { aviso(e.message, 'erro'); }
}

function mudarMes(d) {
    lembrado.mes = somar(lembrado.mes, d);
    recarregar();
}
async function definir() {
    if (await abrirModal(FormMetas, { metas: r.value })) recarregar();
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <div class="periodo" role="group" aria-label="Mês">
            <button type="button" aria-label="Mês anterior" @click="mudarMes(-1)">‹</button>
            <button type="button" aria-pressed="true">{{ nomeMes(r.mes) }}</button>
            <button type="button" aria-label="Próximo mês" @click="mudarMes(1)">›</button>
        </div>
        <button v-if="r.podeEditar" class="botao" type="button" @click="definir">Definir metas do mês</button>
    </div>
    <div class="indicadores tres">
        <div class="cartao indicador"><div class="rotulo-ind">Meta da equipe</div><div class="valor">{{ reais(r.metaTotal) }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Vendido (ganho no mês)</div><div class="valor">{{ reais(r.ganhoTotal) }}</div></div>
        <div class="cartao indicador"><div class="rotulo-ind">Atingido</div><div class="valor">{{ r.pctTotal == null ? '—' : r.pctTotal + '%' }}</div></div>
    </div>
    <section class="cartao" style="padding:8px 12px">
        <h2 style="margin:8px 4px">Ranking</h2>
        <div v-if="r.linhas.length" class="tabela-rolagem"><table>
            <thead><tr><th>#</th><th>Pessoa</th><th class="num">Meta</th><th class="num">Vendido</th><th style="min-width:160px">Valor</th><th class="num opcional">Vendas</th><th class="opcional" style="min-width:140px">Quantidade</th></tr></thead>
            <tbody>
                <tr v-for="l in r.linhas" :key="l.usuario.id" :class="{ eu: l.usuario.id === sessao.usuario.id }">
                    <td>{{ MEDALHA[l.posicao] && l.valorGanho > 0 ? MEDALHA[l.posicao] : l.posicao + 'º' }}</td>
                    <td><strong>{{ l.usuario.nome }}</strong></td>
                    <td class="num"><template v-if="l.metaValor != null">{{ reais(l.metaValor) }}</template><span v-else class="suave">—</span></td>
                    <td class="num">{{ reais(l.valorGanho) }}</td>
                    <td><div class="meta-linha"><BarraMeta :pct="l.pctValor" /></div></td>
                    <td class="num opcional">{{ l.ganhas }}<span v-if="l.metaQuantidade" class="suave"> / {{ l.metaQuantidade }}</span></td>
                    <td class="opcional"><div class="meta-linha"><BarraMeta :pct="l.pctQuantidade" /></div></td>
                </tr>
            </tbody>
        </table></div>
        <div v-else class="vazio"><strong>Ninguém no ranking</strong>Cadastre vendedores e gestores em Equipe.</div>
        <p class="suave pequeno" style="margin:8px 4px">Conta o valor das oportunidades ganhas no mês, pelo responsável.</p>
    </section>
</template>
