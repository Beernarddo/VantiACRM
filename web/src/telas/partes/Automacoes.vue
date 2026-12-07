<!-- Configurações > Automações (admin e gestor): regras que agem sozinhas. Criam tarefa, trocam o responsável,
     mudam a etapa ou deixam um e-mail/WhatsApp pronto a partir de um modelo. (de telas/automacoes.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { equipe } from '@/util/dados.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import FormAutomacao from './FormAutomacao.vue';
import { ACOES, TIPOS, descrever } from './automacoes.js';

defineProps({ params: { type: Array, default: () => [] } });

const [inicial, etapas, campos, modelos, usuarios] = await Promise.all([api.get('/api/automacoes'), api.get('/api/funil/etapas'),
    api.get('/api/funil/etapas/campos'), api.get('/api/modelos').catch(() => []), equipe().catch(() => [])]);
const x = { etapas, campos, modelos, usuarios };
const lista = ref(inicial);
const rodando = ref(false);

async function recarregar() {
    try { lista.value = await api.get('/api/automacoes'); } catch (e) { aviso(e.message, 'erro'); }
}
async function editar(a) {
    if (await abrirModal(FormAutomacao, { opcoes: x, automacao: a })) recarregar();
}
async function rodar() {
    rodando.value = true;
    try { const r = await api.post('/api/automacoes/rodar'); aviso(r.criadas ? `${r.criadas} tarefa(s) criada(s).` : 'Nada novo para criar agora.'); }
    catch (err) { aviso(err.message, 'erro'); }
    finally { rodando.value = false; }
}
async function pausar(a) {
    try { await api.put('/api/automacoes/' + a.id, { ...a, ativo: !a.ativo }); recarregar(); } catch (e) { aviso(e.message, 'erro'); }
}
async function remover(a) {
    if (!await confirmar('Remover automação', 'O que ela já fez (tarefas, trocas) continua como está.', 'Remover', true)) return;
    try { await api.del('/api/automacoes/' + a.id); aviso('Automação removida.'); recarregar(); } catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <p class="suave" style="margin:0">Cada regra age <strong>uma vez</strong> por oportunidade (ou lead/cliente): cria tarefa, troca o responsável,
            muda a etapa ou deixa uma mensagem pronta. As regras de tempo rodam a cada hora.</p>
        <div class="acoes-ficha">
            <button class="botao secundario" type="button" :disabled="rodando" @click="rodar">Rodar agora</button>
            <button class="botao" type="button" @click="editar(null)">Nova automação</button>
        </div>
    </div>
    <section class="cartao">
        <ul v-if="lista.length" class="atividades">
            <li v-for="a in lista" :key="a.id" class="atividade" :class="{ inativo: !a.ativo }"><div class="corpo">
                <strong>{{ TIPOS[a.tipo].nome }}</strong> <span class="selo">{{ ACOES[a.acao || 'TAREFA'].split(' (')[0] }}</span>
                <span v-if="a.ativo" class="selo verde">ativa</span><span v-else class="selo cinza">pausada</span>
                <div class="suave pequeno">{{ descrever(a, x) }}</div></div>
                <button class="botao secundario mini" type="button" @click="pausar(a)">{{ a.ativo ? 'Pausar' : 'Ativar' }}</button>
                <button class="botao secundario mini" type="button" @click="editar(a)">Editar</button>
                <button class="botao perigo mini" type="button" @click="remover(a)">Remover</button></li>
        </ul>
        <div v-else class="vazio"><strong>Nenhuma automação</strong>Sugestões: "Lead parado há 3 dias", "Venda ganha → passar para o pós-venda"
            e "Preencheu Itens da proposta → mover para Proposta".</div>
    </section>
</template>
