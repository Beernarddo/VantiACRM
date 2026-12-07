<!-- Modal "Conectar loja virtual" / "Editar <loja>" (o antigo formLoja de telas/lojas.js).
     abrirModal(FormLoja, { loja, etapas, pessoas }) -> true se salvou | null -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import { NOMES } from './lojas.js';

const props = defineProps({
    loja: { type: Object, default: null },
    etapas: { type: Array, default: () => [] },
    pessoas: { type: Array, default: () => [] },
});
const { fechar } = useModal();
const l = props.loja;

const f = reactive({
    plataforma: l?.plataforma || 'SHOPIFY', nome: l?.nome || '', segredo: '', lojaId: l?.lojaId || '', token: '',
    etapaId: props.etapas.some(e => e.id === l?.etapa?.id) ? l.etapa.id : '',
    responsavelId: props.pessoas.some(p => p.id === l?.responsavel?.id) ? l.responsavel.id : '',
    ganharQuandoPago: !l || !!l.ganharQuandoPago,
});

async function salvar() {
    const dados = {
        plataforma: l?.plataforma || f.plataforma, nome: f.nome, segredo: f.segredo, token: f.token, lojaId: String(f.lojaId ?? ''),
        etapaId: f.etapaId ? Number(f.etapaId) : null, responsavelId: f.responsavelId ? Number(f.responsavelId) : null,
        ganharQuandoPago: f.ganharQuandoPago,
    };
    if (l) await api.put('/api/lojas/' + l.id, dados); else await api.post('/api/lojas', dados);
    aviso(l ? 'Loja salva.' : 'Loja conectada. Agora cadastre a URL do webhook na plataforma.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>{{ l ? 'Editar ' + l.nome : 'Conectar loja virtual' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="lj-plat">Plataforma</label>
                    <select id="lj-plat" v-model="f.plataforma" name="plataforma" :disabled="!!l">
                        <option v-for="(n, k) in NOMES" :key="k" :value="k">{{ n }}</option></select></div>
                <div class="campo"><label for="lj-nome">Nome</label><input id="lj-nome" v-model="f.nome" name="nome" maxlength="80" placeholder="Ex.: Loja online" required></div>
            </div>
            <details class="passos" open><summary>Como ligar</summary><div>
                <ol v-if="f.plataforma === 'SHOPIFY'" class="pequeno">
                    <li>No admin da Shopify: <strong>Configurações › Notificações › Webhooks</strong> (fim da página).</li>
                    <li>Crie webhooks em formato <strong>JSON</strong> com a URL abaixo para os eventos: <em>Criação de pedido</em>, <em>Pagamento do pedido</em>,
                        <em>Atualização do pedido</em> e <em>Cancelamento do pedido</em>.</li>
                    <li>Copie a chave que aparece em "Seus webhooks serão assinados com…" e cole aqui como <strong>segredo</strong>.</li></ol>
                <ol v-else-if="f.plataforma === 'WOOCOMMERCE'" class="pequeno">
                    <li>No WordPress: <strong>WooCommerce › Configurações › Avançado › Webhooks › Adicionar webhook</strong>.</li>
                    <li>Crie dois: tópico <em>Pedido criado</em> e <em>Pedido atualizado</em>, status Ativo, URL de entrega abaixo.</li>
                    <li>Invente um <strong>segredo</strong> (uma senha longa), use o mesmo nos dois webhooks e aqui.</li></ol>
                <ol v-else class="pequeno">
                    <li>No Portal de Parceiros da Nuvemshop, crie um app e instale na sua loja: anote o <strong>ID da loja</strong> (user_id) e o
                        <strong>token de acesso</strong>.</li>
                    <li>O <strong>segredo</strong> é o <em>Client Secret</em> do app.</li>
                    <li>Cadastre os webhooks <em>order/created</em>, <em>order/paid</em> e <em>order/cancelled</em> com a URL abaixo (pela API ou pelo app).</li></ol>
            </div></details>
            <div class="campo"><label for="lj-seg">{{ f.plataforma === 'NUVEMSHOP' ? 'Client Secret do app' : 'Segredo do webhook' }}</label>
                <input id="lj-seg" v-model="f.segredo" name="segredo" type="password" autocomplete="off" :placeholder="l?.segredoFinal ? 'guardado ' + l.segredoFinal + ' (vazio = manter)' : ''"></div>
            <div class="grade-2 compacta" :hidden="f.plataforma !== 'NUVEMSHOP'">
                <div class="campo"><label for="lj-id">ID da loja</label><input id="lj-id" v-model="f.lojaId" name="lojaId" inputmode="numeric"></div>
                <div class="campo"><label for="lj-tok">Token de acesso</label><input id="lj-tok" v-model="f.token" name="token" type="password" autocomplete="off"
                    :placeholder="l?.temToken ? 'guardado (vazio = manter)' : ''"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="lj-etapa">Pedido novo entra em</label>
                    <select id="lj-etapa" v-model="f.etapaId" name="etapaId"><option value="">Primeira etapa do funil</option>
                        <option v-for="e in etapas" :key="e.id" :value="e.id">{{ e.nome }}</option></select></div>
                <div class="campo"><label for="lj-resp">Responsável</label>
                    <select id="lj-resp" v-model="f.responsavelId" name="responsavelId"><option value="">Rodízio de leads (ou quem conectou)</option>
                        <option v-for="p in pessoas" :key="p.id" :value="p.id">{{ p.nome }}</option></select></div>
            </div>
            <label class="linha-check"><input v-model="f.ganharQuandoPago" type="checkbox" name="ganharQuandoPago">
                Pedido pago vira venda ganha automaticamente</label>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ l ? 'Salvar' : 'Conectar' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
