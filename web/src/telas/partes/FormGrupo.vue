<!-- Modal do grupo de conversa da equipe (o antigo formGrupo de telas/conversas.js): criar, editar (quem pode),
     ver os participantes e sair do grupo.

         abrirModal(FormGrupo, { g: null })        // novo grupo
         abrirModal(FormGrupo, { g: dados })       // dados = resposta de /api/chat/grupo/{id}

     Ao salvar, criar ou sair, já leva para o endereço certo (#/conversas/grupo/{id} ou #/conversas). -->
<script setup>
import { inject, reactive } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { confirmar, useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ g: { type: Object, default: null } });
const app = inject('app');
const sessao = useSessao();
const { fechar } = useModal();

const eu = sessao.usuario.id;
const podeEditar = !props.g || props.g.podeEditar;
const pessoas = (await api.get('/api/chat')).pessoas.map(i => i.pessoa).filter(p => p.id !== eu);
const f = reactive({ nome: props.g?.nome || '', membros: (props.g?.membros || []).map(m => m.id).filter(id => pessoas.some(p => p.id === id)) });

async function sair() {
    if (!await confirmar('Sair de ' + props.g.nome + '?', 'Você deixa de ver as mensagens do grupo.', 'Sair', true)) return;
    try {
        await api.post(`/api/chat/grupos/${props.g.id}/sair`);
        fechar();
        app.ir('conversas');
    } catch (e) { aviso(e.message, 'erro'); }
}

async function salvar() {
    if (!podeEditar) return;
    const ids = f.membros.map(Number);
    if (props.g) {
        await api.put('/api/chat/grupos/' + props.g.id, { nome: f.nome, membros: ids });
        fechar();
        aviso('Grupo salvo.');
        app.ir('conversas/grupo/' + props.g.id);
    } else {
        const r = await api.post('/api/chat/grupos', { nome: f.nome, membros: ids });
        fechar();
        app.ir('conversas/grupo/' + r.id);
    }
}
</script>

<template>
    <Modal>
        <h2>{{ g ? g.nome : 'Novo grupo' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div v-if="podeEditar" class="campo"><label for="gr-nome">Nome do grupo</label><input id="gr-nome" v-model="f.nome" name="nome" maxlength="80" placeholder="Ex.: Time Sul" required></div>
            <div class="suave pequeno" style="margin-bottom:6px">{{ podeEditar ? 'Quem participa:' : 'Participantes:' }}</div>
            <div class="caixas">
                <label v-for="p in pessoas" :key="p.id" class="tipo"><input v-model="f.membros" type="checkbox" data-membro :value="p.id" :disabled="!podeEditar"><span>{{ p.nome }}</span></label>
            </div>
            <div class="botoes">
                <button v-if="g" class="botao perigo" type="button" style="margin-right:auto" @click="sair">Sair do grupo</button>
                <button class="botao secundario" type="button" @click="fechar()">{{ podeEditar ? 'Cancelar' : 'Fechar' }}</button>
                <button v-if="podeEditar" class="botao" type="submit" :disabled="enviando">{{ g ? 'Salvar' : 'Criar grupo' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
