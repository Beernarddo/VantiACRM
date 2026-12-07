<!-- Modal "Novo modelo" / "Editar modelo" de mensagem (o antigo formModelo de telas/modelos.js).
     abrirModal(FormModelo, { modelo }) -> true se salvou | false -->
<script setup>
import { computed, nextTick, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { VARIAVEIS, preencher } from '@/util/mensagem.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ modelo: { type: Object, default: null } });
const { fechar } = useModal();
const sessao = useSessao();
const m = props.modelo;

const CANAIS = { WHATSAPP: 'WhatsApp', EMAIL: 'E-mail' };
const exemplo = { nome: 'Maria Souza', empresa: 'Hotel Azul', vendedor: sessao.usuario.nome, minhaEmpresa: sessao.empresa.nome };

const f = reactive({ canal: m?.canal || 'WHATSAPP', nome: m?.nome || '', assunto: m?.assunto || '', corpo: m?.corpo || '' });
const previa = computed(() => preencher(f.corpo, exemplo) || '—');
const campoCorpo = ref(null);

/** Põe a variável onde está o cursor da mensagem. */
async function inserir(v) {
    const t = campoCorpo.value;
    const i = t.selectionStart ?? f.corpo.length;
    f.corpo = f.corpo.slice(0, i) + v + f.corpo.slice(t.selectionEnd ?? i);
    await nextTick();
    t.focus();
}

async function salvar() {
    const corpo = { canal: f.canal, nome: f.nome, assunto: f.assunto, corpo: f.corpo };
    if (m) await api.put('/api/modelos/' + m.id, corpo); else await api.post('/api/modelos', corpo);
    aviso('Modelo salvo.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ m ? 'Editar modelo' : 'Novo modelo' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="mo-canal">Canal</label><select id="mo-canal" v-model="f.canal" name="canal">
                    <option v-for="(n, k) in CANAIS" :key="k" :value="k">{{ n }}</option></select></div>
                <div class="campo"><label for="mo-nome">Nome do modelo</label><input id="mo-nome" v-model="f.nome" name="nome" maxlength="80" required placeholder="Ex.: Primeiro contato"></div>
            </div>
            <div v-show="f.canal === 'EMAIL'" class="campo"><label for="mo-assunto">Assunto do e-mail</label><input id="mo-assunto" v-model="f.assunto" name="assunto" maxlength="160"></div>
            <div class="campo"><label for="mo-corpo">Mensagem</label><textarea id="mo-corpo" ref="campoCorpo" v-model="f.corpo" name="corpo" rows="7" maxlength="4000" required></textarea>
                <div class="dica">Variáveis: <template v-for="(d, v) in VARIAVEIS" :key="v"><button class="link" type="button" :title="d" @click="inserir(v)">{{ v }}</button>{{ ' ' }}</template></div></div>
            <div class="campo"><span class="rotulo">Prévia</span><div class="previa-msg">{{ previa }}</div></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
