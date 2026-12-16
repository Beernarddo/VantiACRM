<!-- Modal "Compartilhar no chat" do BI: escolhe pessoas e grupos da equipe e manda a análise.

         abrirModal(BiCompartilhar, { id: 12, nome: 'Vendas por origem' })

     Quem recebe abre a análise ao vivo e vê os dados que o papel dela permite. -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ id: { type: Number, required: true }, nome: { type: String, required: true } });
const { fechar } = useModal();

const chat = await api.get('/api/chat');
const pessoas = chat.pessoas.map(i => i.pessoa);
const f = reactive({ pessoas: [], grupos: [] });

async function enviar() {
    const r = await api.post(`/api/bi/analises/${props.id}/compartilhar`, { pessoas: f.pessoas.map(Number), grupos: f.grupos.map(Number) });
    fechar(true);
    aviso(r.enviadas === 1 ? 'Análise enviada para 1 conversa.' : `Análise enviada para ${r.enviadas} conversas.`);
}
</script>

<template>
    <Modal>
        <h2>Compartilhar no chat</h2>
        <p class="suave pequeno" style="margin-top:0">“{{ nome }}” vai como mensagem com um link. Quem abrir vê a análise atualizada, só com os dados que o papel dela permite.</p>
        <Formulario :acao="enviar" v-slot="{ enviando }">
            <template v-if="chat.grupos.length">
                <div class="suave pequeno" style="margin-bottom:6px">Grupos</div>
                <div class="caixas" style="margin-bottom:12px">
                    <label v-for="g in chat.grupos" :key="g.id" class="tipo"><input v-model="f.grupos" type="checkbox" data-grupo :value="g.id"><span>{{ g.nome }}</span></label>
                </div>
            </template>
            <div class="suave pequeno" style="margin-bottom:6px">Pessoas</div>
            <div class="caixas">
                <label v-for="p in pessoas" :key="p.id" class="tipo"><input v-model="f.pessoas" type="checkbox" data-pessoa :value="p.id"><span>{{ p.nome }}</span></label>
            </div>
            <div v-if="!pessoas.length && !chat.grupos.length" class="vazio pequeno">Ainda não há outras pessoas na equipe.</div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando || (!f.pessoas.length && !f.grupos.length)">Enviar</button>
            </div>
        </Formulario>
    </Modal>
</template>
