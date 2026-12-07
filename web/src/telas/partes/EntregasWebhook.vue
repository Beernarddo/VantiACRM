<!-- Modal "Entregas de <webhook>": as últimas 50 chamadas que o Vantia fez (ou ainda vai tentar) para o endereço.
     abrirModal(EntregasWebhook, { webhook }) -->
<script setup>
import { api } from '@/api.js';
import { dataHora } from '@/util/formato.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';

const props = defineProps({ webhook: { type: Object, required: true } });
const { fechar } = useModal();

const SITUACAO = { PENDENTE: ['Aguardando', 'ambar'], ENTREGUE: ['Entregue', 'verde'], FALHOU: ['Falhou', 'vermelho'] };
const entregas = await api.get(`/api/webhooks/${props.webhook.id}/entregas`);
</script>

<template>
    <Modal largo>
        <h2>Entregas de {{ webhook.nome }}</h2>
        <p class="suave pequeno">As últimas 50 chamadas para <code>{{ webhook.url }}</code>.</p>
        <div v-if="entregas.length" class="tabela-rolagem"><table>
            <thead><tr><th>Evento</th><th>Situação</th><th class="num">Tentativas</th><th>Resposta</th><th>Criada em</th><th>Entregue em</th></tr></thead>
            <tbody>
                <tr v-for="e in entregas" :key="e.id">
                    <td><code>{{ e.evento }}</code></td>
                    <td><span class="selo" :class="(SITUACAO[e.situacao] || [])[1]">{{ (SITUACAO[e.situacao] || [e.situacao])[0] }}</span></td>
                    <td class="num">{{ e.tentativas }}</td>
                    <td class="pequeno"><template v-if="e.status">{{ e.status }}</template><span v-else-if="!e.erro" class="suave">—</span>
                        <div v-if="e.erro" class="suave">{{ e.erro }}</div></td>
                    <td class="pequeno" style="white-space:nowrap">{{ dataHora(e.criadoEm) }}</td>
                    <td class="pequeno"><template v-if="e.entregueEm">{{ dataHora(e.entregueEm) }}</template>
                        <span v-else-if="e.proximaTentativa" class="suave">nova tentativa {{ dataHora(e.proximaTentativa) }}</span>
                        <span v-else class="suave">—</span></td>
                </tr>
            </tbody>
        </table></div>
        <p v-else class="suave">Nenhuma entrega ainda. Elas aparecem aqui quando acontecer um dos eventos que este webhook recebe.</p>
        <div class="botoes"><button class="botao" type="button" @click="fechar()">Fechar</button></div>
    </Modal>
</template>
