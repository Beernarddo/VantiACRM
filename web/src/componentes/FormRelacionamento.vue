<!-- Registrar (ou corrigir) um contato feito com o cliente (o antigo formRelacionamento).
     Abra com `formRelacionamento(org, contatos, { registro?, tipoInicial?, contatoId? })` de util/formularios.js.
     Devolve true se gravou, false se cancelou. -->
<script setup>
import { reactive } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { opcoesCrm } from '../util/dados.js';
import { vFoco } from '../util/foco.js';
import { hojeIso, numOuNull } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';

const props = defineProps({
    org: { type: Object, required: true },
    contatos: { type: Array, default: () => [] },
    /** Registro existente, para corrigir. */
    registro: { type: Object, default: null },
    tipoInicial: { type: String, default: null },
    contatoId: { type: Number, default: null },
});
const { fechar } = useModal();
const { org, contatos, registro } = props;

const op = await opcoesCrm();
const hoje = hojeIso();
const tipo0 = registro?.tipo || props.tipoInicial || 'Telefone';
const contato0 = registro?.contato?.id ?? props.contatoId;
const f = reactive({
    tipo: op.tipos.includes(tipo0) ? tipo0 : undefined,
    data: registro?.data || hoje,
    contatoId: contatos.some(c => c.id === contato0) ? contato0 : '',
    motivo: op.motivos.includes(registro?.motivo) ? registro.motivo : '',
    descricao: registro?.descricao || '',
});

async function salvar() {
    const corpo = { tipo: f.tipo, data: f.data || null, motivo: f.motivo || null, descricao: f.descricao, contatoId: numOuNull(f.contatoId) };
    if (registro) await api.put('/api/relacionamentos/' + registro.id, corpo);
    else await api.post(`/api/organizacoes/${org.id}/relacionamentos`, corpo);
    aviso(registro ? 'Registro corrigido.' : 'Contato registrado.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ registro ? 'Corrigir registro' : 'Registrar contato' }}</h2>
        <p class="suave">{{ org.nome }}</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><span class="rotulo">Como foi</span>
                <div class="tipos"><label v-for="t in op.tipos" :key="t" class="tipo"><input v-model="f.tipo" type="radio" name="tipo" :value="t"><span>{{ t }}</span></label></div></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="rl-data">Data</label><input id="rl-data" v-model="f.data" name="data" type="date" :max="hoje"></div>
                <div class="campo"><label for="rl-contato">Com quem</label>
                    <select id="rl-contato" v-model="f.contatoId" name="contatoId"><option value="">—</option>
                        <option v-for="c in contatos" :key="c.id" :value="c.id">{{ c.nome }}</option></select></div>
            </div>
            <div class="campo"><label for="rl-motivo">Motivo</label>
                <select id="rl-motivo" v-model="f.motivo" name="motivo"><option value="">—</option>
                    <option v-for="m in op.motivos" :key="m" :value="m">{{ m }}</option></select></div>
            <div class="campo"><label for="rl-desc">O que foi conversado</label><textarea id="rl-desc" v-model="f.descricao" v-foco name="descricao" maxlength="2000" rows="4" required></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ registro ? 'Salvar' : 'Registrar' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
