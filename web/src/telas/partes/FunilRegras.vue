<!-- Configurações > Playbook do funil (#/configuracoes/playbook, admin e gestor): para cada etapa, o objetivo/roteiro
     que o vendedor vê na oportunidade, os campos exigidos para entrar nela e quando a negociação "esfria".
     (de telas/funil-regras.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '../../api.js';
import { useSessao } from '../../lojas/sessao.js';
import { aviso } from '../../util/aviso.js';
import { numOuNull } from '../../util/formato.js';

defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();
const admin = sessao.admin;

const [etapasApi, campos] = await Promise.all([api.get('/api/funil/etapas'), api.get('/api/funil/etapas/campos')]);
// Cada etapa é um formulário próprio: guarda os seus campos, o erro e se está enviando.
const etapas = ref(etapasApi.map(e => ({
    id: e.id, nome: e.nome, probabilidade: e.probabilidade,
    playbook: e.playbook || '',
    marcados: [...(e.camposObrigatorios || [])],
    diasEsfriar: e.diasEsfriar ?? '',
    erro: '', enviando: false,
})));

async function salvar(e) {
    if (e.enviando) return;
    e.erro = '';
    e.enviando = true;
    try {
        await api.put(`/api/funil/etapas/${e.id}/regras`, {
            playbook: e.playbook,
            // Na ordem da lista de campos (não na ordem em que foram marcados).
            camposObrigatorios: campos.filter(c => e.marcados.includes(c.chave)).map(c => c.chave),
            diasEsfriar: numOuNull(e.diasEsfriar),
        });
        aviso('Regras da etapa salvas.');
    } catch (x) {
        e.erro = x?.message || 'Algo deu errado. Tente de novo.';
    } finally {
        e.enviando = false;
    }
}
</script>

<template>
    <p class="suave" style="margin-top:0">O playbook aparece na oportunidade, na etapa em que ela está. Os campos obrigatórios
        são cobrados quando alguém tenta <strong>avançar</strong> para a etapa (voltar não cobra). A negociação aparece como
        <span class="selo frio">Esfriando</span> no funil depois de X dias sem atividade.
        <template v-if="admin">Para criar, renomear ou reordenar etapas, use a aba Conta e funil.</template></p>
    <div class="grade-regras">
        <form v-for="(e, i) in etapas" :key="e.id" class="cartao" :data-etapa="e.id" novalidate @submit.prevent="salvar(e)">
            <h3 style="margin-top:0">{{ i + 1 }}. {{ e.nome }} <span class="suave pequeno">· chance {{ e.probabilidade }}%</span></h3>
            <div class="erro-form" role="alert">{{ e.erro }}</div>
            <div class="campo"><label :for="'pb-' + e.id">Playbook (objetivo e roteiro da etapa)</label>
                <textarea :id="'pb-' + e.id" v-model="e.playbook" name="playbook" rows="4" maxlength="2000" placeholder="Ex.: Objetivo: confirmar a necessidade e quem decide.&#10;1. Ligar e entender o cenário atual&#10;2. Perguntar orçamento e prazo&#10;3. Agendar a apresentação"></textarea></div>
            <fieldset class="campo">
                <legend>Obrigatório para entrar nesta etapa</legend>
                <div class="caixas">
                    <label v-for="c in campos" :key="c.chave" class="tipo"><input v-model="e.marcados" type="checkbox" name="campo" :value="c.chave"><span>{{ c.nome }}</span></label>
                </div>
            </fieldset>
            <div class="campo"><label :for="'esf-' + e.id">Esfria depois de (dias sem atividade)</label>
                <input :id="'esf-' + e.id" v-model="e.diasEsfriar" name="diasEsfriar" type="number" min="1" max="365" placeholder="Não avisar" style="max-width:160px"></div>
            <button class="botao" type="submit" :disabled="e.enviando">Salvar {{ e.nome }}</button>
        </form>
    </div>
</template>
