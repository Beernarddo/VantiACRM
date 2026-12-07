<!-- Configurações › Lojas virtuais (admin): Shopify, WooCommerce e Nuvemshop mandam cada pedido para o funil.
     (de telas/lojas.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { dataHora } from '@/util/formato.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import FormLoja from './FormLoja.vue';
import { NOMES } from './lojas.js';

defineProps({ params: { type: Array, default: () => [] } });

const RESULTADO = {
    CRIADA: ['Oportunidade criada', 'verde'], ATUALIZADA: ['Atualizada', ''], GANHA: ['Venda ganha', 'verde'],
    PERDIDA: ['Cancelado (perdida)', 'ambar'], IGNORADO: ['Ignorado', 'cinza'], ERRO: ['Erro', 'vermelho'],
};

const [inicial, etapas, pessoas] = await Promise.all([api.get('/api/lojas'), api.get('/api/funil/etapas'), api.get('/api/usuarios/resumo')]);
const lojas = ref(inicial);
async function recarregar() {
    try { lojas.value = await api.get('/api/lojas'); } catch (e) { aviso(e.message, 'erro'); }
}

const corpo = l => ({ plataforma: l.plataforma, nome: l.nome, etapaId: l.etapa?.id || null, responsavelId: l.responsavel?.id || null,
    ganharQuandoPago: l.ganharQuandoPago, lojaId: l.lojaId });

const resumo = l => `${l.pedidos} pedido(s)${l.ultimoPedidoEm ? ' · último ' + dataHora(l.ultimoPedidoEm) : ''} · entra em ${l.etapa?.nome || 'primeira etapa'} · `
    + (l.responsavel ? 'para ' + l.responsavel.nome : 'rodízio de leads (ou quem conectou)') + (l.ganharQuandoPago ? '' : ' · pago não vira ganha');

async function formLoja(l) {
    if (await abrirModal(FormLoja, { loja: l, etapas, pessoas })) recarregar();
}
async function pausar(l) {
    try {
        await api.put('/api/lojas/' + l.id, { ...corpo(l), ativo: !l.ativo });
        aviso(l.ativo ? 'Loja pausada: os pedidos não entram até retomar.' : 'Loja retomada.');
        recarregar();
    } catch (e) { aviso(e.message, 'erro'); }
}
async function remover(l) {
    if (!await confirmar('Remover ' + l.nome + '?', 'Os pedidos param de entrar. As oportunidades já criadas continuam no funil.', 'Remover', true)) return;
    try { await api.del('/api/lojas/' + l.id); recarregar(); } catch (e) { aviso(e.message, 'erro'); }
}
async function copiar(texto) {
    try { await navigator.clipboard.writeText(texto); aviso('Copiado.'); } catch { }
}
</script>

<template>
    <div class="cartao" style="max-width:980px">
        <div class="cabecalho" style="margin-bottom:8px">
            <div><h2 style="margin:0">Lojas virtuais</h2>
                <p class="suave pequeno" style="margin:4px 0 0">Cada pedido da loja vira uma oportunidade: entra na etapa escolhida, vira <strong>venda ganha</strong>
                    quando é pago e <strong>perdida</strong> se for cancelado. O cliente vira contato (achado pelo e-mail ou telefone, sem duplicar).</p></div>
            <button class="botao" type="button" @click="formLoja(null)">Conectar loja</button>
        </div>
        <template v-if="lojas.length">
            <section v-for="l in lojas" :key="l.id" class="loja-cartao">
                <header>
                    <div><strong>{{ l.nome }}</strong> <span class="selo">{{ NOMES[l.plataforma] }}</span>
                        <span v-if="l.ativo" class="selo verde">Recebendo</span><span v-else class="selo cinza">Pausada</span>
                        <div class="suave pequeno">{{ resumo(l) }}</div></div>
                    <div class="acoes">
                        <button class="botao secundario mini" type="button" @click="formLoja(l)">Editar</button>
                        <button class="botao secundario mini" type="button" @click="pausar(l)">{{ l.ativo ? 'Pausar' : 'Retomar' }}</button>
                        <button class="botao perigo mini" type="button" @click="remover(l)">Remover</button>
                    </div>
                </header>
                <div class="webhook-caixa"><div class="pequeno suave">URL do webhook (clique para copiar)</div><code @click="copiar(l.webhookUrl)">{{ l.webhookUrl }}</code></div>
                <div v-if="l.eventos.length" class="tabela-rolagem"><table class="tabela-dados">
                    <thead><tr><th>Recebido</th><th>Pedido</th><th>Evento</th><th>Resultado</th><th>Detalhe</th></tr></thead>
                    <tbody>
                        <tr v-for="(ev, i) in l.eventos" :key="i">
                            <td style="white-space:nowrap">{{ dataHora(ev.recebidoEm) }}</td>
                            <td><a v-if="ev.oportunidadeId" :href="'#/oportunidade/' + ev.oportunidadeId">{{ ev.pedido || '—' }}</a><template v-else>{{ ev.pedido || '—' }}</template></td>
                            <td class="suave">{{ ev.evento || '—' }}</td>
                            <td><span class="selo" :class="RESULTADO[ev.resultado][1]">{{ RESULTADO[ev.resultado][0] }}</span></td>
                            <td class="pequeno">{{ ev.detalhe || '' }}</td>
                        </tr>
                    </tbody>
                </table></div>
                <p v-else class="suave pequeno">Nenhum pedido recebido ainda. Faça um pedido de teste na loja para conferir.</p>
            </section>
        </template>
        <div v-else class="vazio"><strong>Nenhuma loja conectada</strong>Conecte a Shopify, o WooCommerce ou a Nuvemshop para os pedidos entrarem no funil sozinhos.</div>
    </div>
</template>
