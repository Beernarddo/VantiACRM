<!-- Configurações > Modelos de mensagem (admin e gestor): textos prontos de WhatsApp e e-mail. (de telas/modelos.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { esquecerModelos } from '@/util/dados.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import FormModelo from './FormModelo.vue';

defineProps({ params: { type: Array, default: () => [] } });

const CANAIS = { WHATSAPP: 'WhatsApp', EMAIL: 'E-mail' };

const lista = ref(await api.get('/api/modelos'));
const doCanal = canal => lista.value.filter(m => m.canal === canal);

async function recarregar() {
    esquecerModelos();
    try { lista.value = await api.get('/api/modelos'); } catch (e) { aviso(e.message, 'erro'); }
}
async function editar(m) {
    if (await abrirModal(FormModelo, { modelo: m })) recarregar();
}
async function remover(m) {
    if (!await confirmar('Remover modelo', `"${m.nome}" deixa de aparecer para a equipe.`, 'Remover', true)) return;
    try { await api.del('/api/modelos/' + m.id); aviso('Modelo removido.'); recarregar(); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <p class="suave" style="margin:0">Textos prontos que a equipe usa nos botões de WhatsApp e e-mail da ficha do cliente.
            O envio fica registrado sozinho no relacionamento.</p>
        <button class="botao" type="button" @click="editar(null)">Novo modelo</button>
    </div>
    <div class="grade-2" style="align-items:start">
        <section v-for="(nome, canal) in CANAIS" :key="canal" class="cartao"><h2>{{ nome }}</h2>
            <ul v-if="doCanal(canal).length" class="atividades">
                <li v-for="m in doCanal(canal)" :key="m.id" class="atividade"><div class="corpo"><strong>{{ m.nome }}</strong>
                    <div class="suave pequeno" style="white-space:pre-wrap">{{ m.assunto ? m.assunto + ' — ' : '' }}{{ m.corpo.length > 140 ? m.corpo.slice(0, 140) + '…' : m.corpo }}</div></div>
                    <button class="botao secundario mini" type="button" @click="editar(m)">Editar</button>
                    <button class="botao perigo mini" type="button" @click="remover(m)">Remover</button></li>
            </ul>
            <p v-else class="suave">Nenhum modelo.</p>
        </section>
    </div>
</template>
