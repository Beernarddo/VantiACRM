<!-- Editar pós-venda do cliente: farol, periodicidade, status, potencial, share, PA, comentário (o antigo
     formPosVenda). Abra com `formPosVenda(org)` de util/formularios.js. Devolve o cliente salvo, ou null. -->
<script setup>
import { reactive } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { opcoesCrm } from '../util/dados.js';
import { lerValor, numOuNull, valorParaInput } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';

const props = defineProps({ org: { type: Object, required: true } });
const { fechar } = useModal();
const { org } = props;

const op = await opcoesCrm();
// Valor salvo que saiu da lista de opções aparece como vazio (igual ao antigo).
const daLista = (lista, atual) => (lista.includes(atual) ? atual : '');
const f = reactive({
    farol: daLista(op.farois, org.farol),
    periodicidade: daLista(op.periodicidades, org.periodicidade),
    statusPosVenda: daLista(op.motivos, org.statusPosVenda),
    potencial: valorParaInput(org.potencial),
    share: org.share ?? '',
    quantidadePa: org.quantidadePa ?? '',
    comentario: org.comentarioPosVenda || '',
});

async function salvar() {
    const salvo = await api.put(`/api/organizacoes/${org.id}/pos-venda`, {
        farol: f.farol || null, periodicidade: f.periodicidade || null, statusPosVenda: f.statusPosVenda || null,
        potencial: lerValor(f.potencial), share: lerValor(f.share), quantidadePa: numOuNull(f.quantidadePa),
        comentario: f.comentario,
    });
    aviso('Pós-venda salvo.');
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>Pós-venda</h2>
        <p class="suave">{{ org.nome }}</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="pv-farol">Farol</label>
                    <select id="pv-farol" v-model="f.farol" name="farol"><option value="">Sem farol</option>
                        <option v-for="v in op.farois" :key="v" :value="v">{{ v }}</option></select></div>
                <div class="campo"><label for="pv-periodicidade">Periodicidade de contato</label>
                    <select id="pv-periodicidade" v-model="f.periodicidade" name="periodicidade"><option value="">—</option>
                        <option v-for="v in op.periodicidades" :key="v" :value="v">{{ v }}</option></select></div>
            </div>
            <div class="campo"><label for="pv-statusPosVenda">Status do pós-venda</label>
                <select id="pv-statusPosVenda" v-model="f.statusPosVenda" name="statusPosVenda"><option value="">—</option>
                    <option v-for="v in op.motivos" :key="v" :value="v">{{ v }}</option></select></div>
            <div class="grade-3 compacta">
                <div class="campo"><label for="pv-pot">Potencial (R$)</label><input id="pv-pot" v-model="f.potencial" name="potencial" inputmode="decimal"></div>
                <div class="campo"><label for="pv-share">Share (%)</label><input id="pv-share" v-model="f.share" name="share" inputmode="decimal"></div>
                <div class="campo"><label for="pv-pa">Qtd. de PA</label><input id="pv-pa" v-model="f.quantidadePa" name="quantidadePa" type="number" min="0"></div>
            </div>
            <div class="campo"><label for="pv-com">Comentário</label><textarea id="pv-com" v-model="f.comentario" name="comentario" maxlength="3000" rows="3"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
