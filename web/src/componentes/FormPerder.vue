<!-- Marca a oportunidade como perdida: motivo da lista da empresa (Configurações › Motivos de perda) + detalhe
     livre (o antigo formPerder). Abra com `formPerder(op)` de util/formularios.js.
     Devolve a oportunidade atualizada, ou null se cancelou. Não mostra aviso: quem chamou avisa. -->
<script setup>
import { reactive } from 'vue';
import { api } from '../api.js';
import { useModal } from '../util/modais.js';
import { MOTIVOS_PERDA } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';

const props = defineProps({ op: { type: Object, required: true } });
const { fechar } = useModal();

const motivos = await api.get('/api/motivos-perda').catch(() => []);
const f = reactive({ motivo: '', detalhe: '' });

async function perder() {
    if (!f.motivo) throw new Error('Escolha o motivo da perda.');
    const salvo = await api.post(`/api/oportunidades/${props.op.id}/perder`, { motivo: f.motivo, detalhe: f.detalhe });
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>Marcar como perdida</h2>
        <p class="suave">{{ op.titulo }}</p>
        <Formulario :acao="perder" v-slot="{ enviando }">
            <div class="campo"><label for="p-motivo">Motivo da perda</label>
                <select v-if="motivos.length" id="p-motivo" v-model="f.motivo" name="motivo" required><option value="">Escolha…</option>
                    <option v-for="m in motivos" :key="m.id ?? m.nome" :value="m.nome">{{ m.nome }}</option></select>
                <template v-else>
                    <input id="p-motivo" v-model="f.motivo" name="motivo" maxlength="200" list="motivos" required>
                    <datalist id="motivos"><option v-for="m in MOTIVOS_PERDA" :key="m" :value="m" /></datalist>
                </template>
                <div class="dica">Os motivos aparecem no relatório de vendas.</div></div>
            <div class="campo"><label for="p-detalhe">Detalhe (opcional)</label>
                <textarea id="p-detalhe" v-model="f.detalhe" name="detalhe" maxlength="500" rows="2" placeholder="Ex.: fechou com a Concorrente X por R$ 900/mês"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao perigo" type="submit" :disabled="enviando">Marcar como perdida</button>
            </div>
        </Formulario>
    </Modal>
</template>
