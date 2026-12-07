<!-- Gera a oportunidade a partir do lead: empresa, contato e oportunidade de uma vez (o antigo formConverter).
     Abra com `formConverter(lead)` de util/formularios.js. Devolve a oportunidade criada, ou null se cancelou. -->
<script setup>
import { reactive } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { lerValor, numOuNull } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CamposProdutoTipo from './CamposProdutoTipo.vue';
import CamposValores from './CamposValores.vue';

const props = defineProps({ lead: { type: Object, required: true } });
const { fechar } = useModal();
const { lead } = props;

const etapas = await api.get('/api/funil/etapas');
const f = reactive({ etapaId: etapas[0]?.id ?? '', produto: '', tipo: '', mensalidade: '', instalacao: '', valor: '', previsaoFechamento: '' });

async function gerar() {
    const op = await api.post(`/api/leads/${lead.id}/converter`, {
        etapaId: numOuNull(f.etapaId), tipo: f.tipo || null, previsaoFechamento: f.previsaoFechamento || null,
        valor: lerValor(f.valor), mensalidade: lerValor(f.mensalidade), instalacao: lerValor(f.instalacao),
    });
    aviso('Oportunidade gerada.');
    fechar(op);
}
</script>

<template>
    <Modal>
        <h2>Gerar oportunidade</h2>
        <p class="suave">{{ lead.razaoSocial }}{{ lead.interesse ? ' · ' + lead.interesse : '' }}</p>
        <p class="pequeno">A empresa é achada pelo CNPJ (ou cadastrada), <template v-if="lead.contatoNome">o contato <strong>{{ lead.contatoNome }}</strong> é cadastrado</template><template v-else>sem contato</template> e o lead fica como <strong>Convertido</strong>.</p>
        <Formulario :acao="gerar" v-slot="{ enviando }">
            <CamposProdutoTipo pre="cv" :form="f" sem-produto>
                <template #antes>
                    <div class="campo"><label for="cv-etapa">Etapa</label>
                        <select id="cv-etapa" v-model="f.etapaId" name="etapaId"><option v-for="e in etapas" :key="e.id" :value="e.id">{{ e.nome }}</option></select></div>
                </template>
            </CamposProdutoTipo>
            <CamposValores pre="cv" :form="f" />
            <div class="campo"><label for="cv-prev">Previsão de fechamento</label><input id="cv-prev" v-model="f.previsaoFechamento" name="previsaoFechamento" type="date"></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Gerar oportunidade</button>
            </div>
        </Formulario>
    </Modal>
</template>
