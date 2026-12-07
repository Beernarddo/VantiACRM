<!-- Modal que mostra UMA vez um segredo recém-criado (chave de API ou segredo de webhook), com botão de copiar.
     abrirModal(SegredoGerado, { titulo: 'Chave gerada', segredo, nome: 'chave' | 'segredo' })
     nome = como chamar o que está sendo mostrado nos avisos ("Chave copiada." / "Segredo copiado."). -->
<script setup>
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';

const props = defineProps({
    titulo: { type: String, required: true },
    segredo: { type: String, required: true },
    nome: { type: String, default: 'chave' },
});
const { fechar } = useModal();
const chave = props.nome === 'chave';

async function copiar() {
    try { await navigator.clipboard.writeText(props.segredo); aviso(chave ? 'Chave copiada.' : 'Segredo copiado.'); }
    catch { aviso(chave ? 'Não deu para copiar. Selecione a chave e copie.' : 'Não deu para copiar. Selecione o segredo e copie.', 'erro'); }
}
</script>

<template>
    <Modal>
        <h2>{{ titulo }}</h2>
        <p>Copie agora e guarde em lugar seguro. <strong>{{ chave ? 'Ela não aparece de novo.' : 'Ele não aparece de novo.' }}</strong></p>
        <p v-if="!chave" class="suave pequeno">É com este segredo que o seu sistema confere a assinatura (<code>X-Vantia-Assinatura</code>) de cada chamada.</p>
        <div class="senha-mostrada" style="font-size:14px;word-break:break-all">{{ segredo }}</div>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="copiar">Copiar</button>
            <button class="botao" type="button" @click="fechar()">Pronto, guardei</button>
        </div>
    </Modal>
</template>
