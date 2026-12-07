<!-- Ficha do cliente > Contratos: o que o cliente TEM contratado (produto, valor mensal, início, vencimento, status),
     com os totais no topo. Só aparece para quem cuida do cliente (gestão, o responsável, ou cliente sem responsável):
     a API devolve podeVer=false para os demais e o bloco some.

         <ContratosCliente :organizacao-id="id" @mudou="recarregar" />

     @mudou: um contrato ativo transforma a empresa em cliente e pode recuar o "cliente desde" (a ficha recarrega). -->
<script setup>
import { computed, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { data, reais } from '@/util/formato.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import FormContrato from './FormContrato.vue';

const props = defineProps({ organizacaoId: { type: Number, required: true } });
const emit = defineEmits(['mudou']);

const STATUS = { ATIVO: 'Ativo', ENCERRADO: 'Encerrado', CANCELADO: 'Cancelado' };
const d = ref(null);
const erro = ref('');
/** Os que já acabaram ficam recolhidos: o que interessa no dia a dia é o que está valendo. */
const verTodos = ref(false);

async function carregar() {
    try { d.value = await api.get(`/api/organizacoes/${props.organizacaoId}/contratos`); erro.value = ''; }
    catch (e) { erro.value = e.message; }
}
// Sem "await": a ficha não espera (nem quebra) por causa deste bloco.
carregar();

const itens = computed(() => d.value?.itens ?? []);
const ativos = computed(() => itens.value.filter(c => c.status === 'ATIVO'));
const acabados = computed(() => itens.value.filter(c => c.status !== 'ATIVO'));
const visiveis = computed(() => (verTodos.value ? itens.value : ativos.value));

function prazo(c) {
    if (!c.prazoMeses) return 'sem prazo';
    return c.prazoMeses + (c.prazoMeses === 1 ? ' mês' : ' meses');
}
/** Texto pequeno debaixo do vencimento: quanto falta, ou há quanto tempo venceu. */
function falta(c) {
    if (c.diasParaVencer == null) return '';
    const n = c.diasParaVencer;
    if (n < 0) return `venceu há ${-n} dia${n === -1 ? '' : 's'}`;
    if (n === 0) return c.renovacaoAutomatica ? 'renova hoje' : 'vence hoje';
    return `em ${n} dia${n === 1 ? '' : 's'}`;
}

async function mudou(msg) {
    if (msg) aviso(msg);
    await carregar();
    emit('mudou');
}
async function novo() { if (await abrirModal(FormContrato, { organizacaoId: props.organizacaoId })) mudou(); }
async function editar(c) { if (await abrirModal(FormContrato, { organizacaoId: props.organizacaoId, contrato: c })) mudou(); }
async function encerrar(c, status) {
    const cancelar = status === 'CANCELADO';
    const ok = await confirmar(cancelar ? 'Cancelar contrato' : 'Encerrar contrato',
        `"${c.produto}" deixa de contar nos ativos e no valor mensal do cliente, com a data de hoje. ` +
        (cancelar ? 'Use quando o cliente saiu antes do fim.' : 'Use quando o contrato chegou ao fim.') +
        ' Dá para reativar depois em "editar".', cancelar ? 'Cancelar contrato' : 'Encerrar', true);
    if (!ok) return;
    try { await api.post(`/api/contratos/${c.id}/encerrar`, { status }); mudou(cancelar ? 'Contrato cancelado.' : 'Contrato encerrado.'); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <section v-if="erro || (d && d.podeVer)" class="cartao" data-contratos>
        <div class="cabecalho" style="margin-bottom:8px">
            <div><h2 style="margin:0">Contratos</h2>
                <p v-if="d && d.totais" class="suave" style="margin:2px 0 0" data-totais>
                    <template v-if="d.totais.ativos"><strong>{{ d.totais.ativos }}</strong> ativo{{ d.totais.ativos === 1 ? '' : 's' }} · <strong>{{ reais(d.totais.valorMensalAtivo) }}</strong> por mês<template
                        v-if="d.totais.proximoVencimento"> · próximo vencimento <span :class="{ atrasada: d.totais.emAlerta > 0 }">{{ data(d.totais.proximoVencimento) }}</span></template></template>
                    <template v-else>Nenhum contrato ativo</template>
                </p></div>
            <button v-if="d && d.podeEditar" class="botao secundario mini" type="button" @click="novo">+ Contrato</button>
        </div>
        <p v-if="erro" class="suave">Não foi possível carregar os contratos: {{ erro }} <button class="link" type="button" @click="carregar">tentar de novo</button></p>
        <template v-else>
            <div v-if="visiveis.length" class="tabela-rolagem"><table>
                <thead><tr><th>Produto</th><th class="num">Valor mensal</th><th class="opcional">Início</th><th>Vencimento</th><th>Status</th><th v-if="d.podeEditar"></th></tr></thead>
                <tbody>
                    <tr v-for="c in visiveis" :key="c.id" :data-contrato="c.id">
                        <td><span class="forte">{{ c.produto }}</span><template v-if="Number(c.quantidade) !== 1"> <span class="suave pequeno">× {{ Number(c.quantidade).toLocaleString('pt-BR') }}</span></template>
                            <div class="suave pequeno">{{ c.numero ? 'nº ' + c.numero : 'sem número' }}</div></td>
                        <td class="num">{{ reais(c.valorMensal) }}<div v-if="Number(c.valorInstalacao) > 0" class="suave pequeno">+ {{ reais(c.valorInstalacao) }} de instalação</div></td>
                        <td class="opcional">{{ data(c.dataInicio) }}<div class="suave pequeno">{{ prazo(c) }}</div></td>
                        <td v-if="c.status === 'ATIVO'">
                            <template v-if="c.vencimento"><span :class="{ atrasada: c.alerta }" :style="c.alerta ? 'font-weight:600' : ''">{{ data(c.vencimento) }}</span>
                                <div class="pequeno" :class="c.alerta ? 'atrasada' : 'suave'">{{ c.renovacaoAutomatica ? 'renova sozinho · ' : '' }}{{ falta(c) }}</div></template>
                            <span v-else class="suave">{{ c.renovacaoAutomatica ? 'renova sozinho' : 'sem prazo' }}</span>
                        </td>
                        <td v-else><span class="suave">{{ c.status === 'CANCELADO' ? 'cancelado em' : 'encerrado em' }}</span> {{ data(c.dataFim) }}</td>
                        <td><span class="selo" :class="c.status === 'ATIVO' ? 'verde' : c.status === 'CANCELADO' ? 'vermelho' : 'cinza'">{{ STATUS[c.status] || c.status }}</span></td>
                        <td v-if="d.podeEditar" style="white-space:nowrap;text-align:right">
                            <button class="link" type="button" @click="editar(c)">editar</button>
                            <template v-if="c.status === 'ATIVO'">{{ ' ' }}<button class="link" type="button" @click="encerrar(c, 'ENCERRADO')">encerrar</button>
                                {{ ' ' }}<button class="link" type="button" @click="encerrar(c, 'CANCELADO')">cancelar</button></template>
                        </td>
                    </tr>
                </tbody>
            </table></div>
            <p v-else-if="!itens.length" class="suave">Nenhum contrato cadastrado. Cadastre o que o cliente tem contratado para acompanhar valor mensal e vencimento.</p>
            <p v-if="acabados.length" class="suave pequeno" style="margin:8px 0 0">
                <button class="link" type="button" @click="verTodos = !verTodos">{{ verTodos ? 'Mostrar só os ativos' : `Ver também os ${acabados.length} encerrado(s)/cancelado(s)` }}</button></p>
        </template>
    </section>
</template>
