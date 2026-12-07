<!-- Modal "Novo webhook" / "Editar webhook" da tela de Integrações: nome, endereço e os eventos que ele recebe.
     abrirModal(FormWebhook, { webhook, catalogo })
       novo   -> resposta de POST /api/webhooks ({ webhook, segredo }) | null
       editar -> webhook salvo | null -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({
    webhook: { type: Object, default: null },
    /** [{ evento, descricao }] de GET /api/webhooks/catalogo. */
    catalogo: { type: Array, default: () => [] },
});
const { fechar } = useModal();
const w = props.webhook;

const f = reactive({ nome: w?.nome || '', url: w?.url || '' });
const todos = ref(!w || w.eventos.includes('*'));
const marcados = ref(w ? w.eventos.filter(e => e !== '*') : []);

// Um webhook criado pela API pode assinar um grupo com curinga (ex.: "lead.*"), que não está no catálogo:
// aparece na lista também, para não se perder ao salvar.
const conhecidos = new Set(props.catalogo.map(c => c.evento));
const opcoes = [
    ...marcados.value.filter(e => !conhecidos.has(e)).map(e => ({ evento: e, descricao: 'Grupo de eventos' })),
    ...props.catalogo,
];

async function salvar() {
    if (!todos.value && !marcados.value.length) throw new Error('Escolha pelo menos um evento ou marque "Todos os eventos".');
    const corpo = { nome: f.nome, url: f.url, eventos: todos.value ? ['*'] : [...marcados.value] };
    if (w) {
        const salvo = await api.put('/api/webhooks/' + w.id, corpo);
        aviso('Webhook salvo.');
        fechar(salvo);
    } else {
        fechar(await api.post('/api/webhooks', corpo));
    }
}
</script>

<template>
    <Modal>
        <h2>{{ w ? 'Editar webhook' : 'Novo webhook' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="wh-nome">Nome</label><input id="wh-nome" v-model="f.nome" name="nome" maxlength="80" required placeholder="Ex.: ERP, Planilha de vendas, Automação">
                <div class="dica">Para você saber depois qual sistema recebe estes avisos.</div></div>
            <div class="campo"><label for="wh-url">Endereço (URL)</label><input id="wh-url" v-model="f.url" name="url" type="url" maxlength="500" required placeholder="https://seusistema.com.br/vantia">
                <div class="dica">Precisa ser um endereço público, começando com https://</div></div>
            <div class="campo"><span class="rotulo">Eventos</span>
                <label class="linha-check wh-todos"><input v-model="todos" type="checkbox"> Todos os eventos</label>
                <div v-if="!todos" class="wh-eventos">
                    <label v-for="o in opcoes" :key="o.evento" class="linha-check"><input v-model="marcados" type="checkbox" :value="o.evento">
                        <span><code>{{ o.evento }}</code> <span class="suave pequeno">{{ o.descricao }}</span></span></label>
                </div>
                <div v-else class="dica">O webhook recebe tudo o que acontecer, inclusive eventos que forem criados no futuro.</div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ w ? 'Salvar' : 'Criar webhook' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>

<style scoped>
.wh-todos { margin: 4px 0 8px; }
.wh-eventos { max-height: 260px; overflow: auto; border: 1px solid var(--linha); border-radius: var(--raio-botao); padding: 8px 12px; }
.wh-eventos .linha-check { margin: 6px 0; align-items: flex-start; }
.wh-eventos .linha-check input { margin-top: 3px; }
</style>
