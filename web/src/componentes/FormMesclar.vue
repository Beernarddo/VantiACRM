<!-- "Mesclar duplicado" (gestão): escolhe o cadastro repetido e junta tudo dele neste cliente (o antigo mesclar).
     Abra com `mesclar(principal)` de util/formularios.js. Devolve true se mesclou, false se cancelou. -->
<script setup>
import { ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { confirmar, useModal } from '../util/modais.js';
import { vFoco } from '../util/foco.js';
import { cnpjFmt } from '../util/formato.js';
import Modal from './Modal.vue';

const props = defineProps({ principal: { type: Object, required: true } });
const { fechar } = useModal();

const q = ref('');
const itens = ref(null);   // null = ainda não buscou (menos de 2 letras)
let relogio, vez = 0;

async function buscar() {
    const minha = ++vez;
    if (q.value.trim().length < 2) { itens.value = null; return; }
    const r = await api.get('/api/organizacoes?tamanho=10&q=' + encodeURIComponent(q.value));
    if (minha !== vez) return;
    itens.value = (r.itens || r).filter(x => x.id !== props.principal.id);
}
function digitou() {
    clearTimeout(relogio);
    relogio = setTimeout(() => buscar().catch(err => aviso(err.message, 'erro')), 250);
}

async function juntar(dup) {
    if (!await confirmar('Mesclar cadastros', `"${dup.nome}" será juntado em "${props.principal.nome}" e apagado. Não dá para desfazer.`, 'Mesclar', true)) return;
    try {
        const r = await api.post(`/api/organizacoes/${props.principal.id}/mesclar`, { duplicadoId: dup.id });
        aviso(`Mesclado: ${r.contatos} contato(s), ${r.oportunidades} oportunidade(s), ${r.atividades} atividade(s), ${r.anexos} anexo(s).`);
        fechar(true);
    } catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>Mesclar cadastro duplicado</h2>
        <p class="suave">Busque o cadastro repetido. Contatos, oportunidades, atividades, leads, relacionamento e anexos dele
            passam para <strong>{{ principal.nome }}</strong>, e o repetido é apagado.</p>
        <div class="campo"><label for="mz-q">Buscar cliente</label><input id="mz-q" v-model="q" v-foco type="search" placeholder="Nome, CNPJ ou telefone" autocomplete="off" @input="digitou"></div>
        <div>
            <template v-if="itens">
                <ul v-if="itens.length" class="atividades">
                    <li v-for="x in itens" :key="x.id" class="atividade"><div class="corpo"><strong>{{ x.nome }}</strong>
                        <div class="suave pequeno">{{ [cnpjFmt(x.documento), x.cidade, x.responsavel?.nome].filter(Boolean).join(' · ') || '—' }}</div></div>
                        <button class="botao mini" type="button" @click="juntar(x)">Juntar aqui</button></li>
                </ul>
                <p v-else class="suave">Nenhum outro cadastro encontrado.</p>
            </template>
        </div>
        <div class="botoes"><button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button></div>
    </Modal>
</template>
