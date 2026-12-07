<!-- Cartão de filtros das tabelas do CRM (os antigos cartaoFiltros + ligarFiltros de telas/crm-filtros.js).

         <CrmFiltros :f="f" :padrao="padrao" :opcoes="{ status: [[valor, nome]], rotuloProduto, produtos: [], etapas?, placeholder, semResponsavel? }" @mudou="recarregar" />

     opcoes.semResponsavel (Leads): acrescenta "Sem responsável" ao filtro de responsável (f.resp = 'sem'), que só a gestão vê.

     f: o objeto reativo dos filtros da tela (status, etapa, resp, produto, periodo, de, ate, q, pagina) — o cartão
     escreve nele e avisa com @mudou (a busca espera 350 ms sem digitar). padrao(): devolve os filtros limpos. -->
<script setup>
import { onUnmounted } from 'vue';
import { useSessao } from '@/lojas/sessao.js';
import { equipe } from '@/util/dados.js';
import { PERIODOS } from './crm-filtros.js';

const props = defineProps({
    f: { type: Object, required: true },
    opcoes: { type: Object, required: true },
    padrao: { type: Function, required: true },
});
const emit = defineEmits(['mudou']);
const sessao = useSessao();

let relogio;
onUnmounted(() => clearTimeout(relogio));

const time = sessao.gerencia ? await equipe() : [];

/** Atualiza o filtro `k` com o que está no campo, volta para a primeira página e avisa a tela. */
function mudar(k, ev) {
    props.f[k] = ev.target.value || null;
    props.f.pagina = 0;
    clearTimeout(relogio);
    relogio = setTimeout(() => emit('mudou'), k === 'q' ? 350 : 0);
}

function limpar() {
    clearTimeout(relogio);
    Object.assign(props.f, props.padrao(), { pagina: 0 });
    emit('mudou');
}
</script>

<template>
    <div class="cartao filtros filtros-crm">
        <div class="campo"><label for="cf-status">Status</label>
            <select id="cf-status" data-f="status" @change="mudar('status', $event)">
                <option v-for="[v, n] in opcoes.status" :key="v" :value="v" :selected="v === f.status">{{ n }}</option>
            </select></div>
        <div v-if="opcoes.etapas" class="campo"><label for="cf-etapa">Etapa</label>
            <select id="cf-etapa" data-f="etapa" @change="mudar('etapa', $event)">
                <option value="" :selected="!f.etapa">Todas</option>
                <option v-for="e in opcoes.etapas" :key="e.id" :value="e.id" :selected="String(e.id) === String(f.etapa ?? '')">{{ e.nome }}</option>
            </select></div>
        <div v-if="sessao.gerencia" class="campo"><label for="cf-resp">Responsável</label>
            <select id="cf-resp" data-f="resp" @change="mudar('resp', $event)">
                <option value="" :selected="!f.resp">Todos</option>
                <option v-if="opcoes.semResponsavel" value="sem" :selected="f.resp === 'sem'">Sem responsável</option>
                <option v-for="u in time" :key="u.id" :value="u.id" :selected="String(u.id) === String(f.resp ?? '')">{{ u.nome }}</option>
            </select></div>
        <div class="campo"><label for="cf-prod">{{ opcoes.rotuloProduto }}</label>
            <select id="cf-prod" data-f="produto" @change="mudar('produto', $event)">
                <option value="" :selected="!f.produto">Todos</option>
                <option v-for="p in opcoes.produtos" :key="p" :value="p" :selected="p === f.produto">{{ p }}</option>
            </select></div>
        <div class="campo"><label for="cf-periodo">Período (inclusão)</label>
            <select id="cf-periodo" data-f="periodo" @change="mudar('periodo', $event)">
                <option v-for="(n, k) in PERIODOS" :key="k" :value="k" :selected="k === f.periodo">{{ n }}</option>
            </select></div>
        <template v-if="f.periodo === 'personalizado'">
            <div class="campo"><label for="cf-de">Data de</label><input id="cf-de" type="date" data-f="de" :value="f.de || ''" @change="mudar('de', $event)"></div>
            <div class="campo"><label for="cf-ate">Data até</label><input id="cf-ate" type="date" data-f="ate" :value="f.ate || ''" @change="mudar('ate', $event)"></div>
        </template>
        <div class="campo campo-busca-crm"><label for="cf-q">Busca</label>
            <input id="cf-q" type="search" data-f="q" :value="f.q || ''" :placeholder="opcoes.placeholder" @input="mudar('q', $event)"></div>
        <div class="campo"><span class="rotulo">&nbsp;</span><button class="botao secundario" type="button" @click="limpar">Limpar filtros</button></div>
    </div>
</template>
