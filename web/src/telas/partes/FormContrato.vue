<!-- Modal "Novo contrato" / "Editar contrato" da ficha do cliente.
     abrirModal(FormContrato, { organizacaoId, contrato }) -> true se salvou ou excluiu | false -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { data, lerValor, numOuNull, paraInputData, valorParaInput } from '@/util/formato.js';
import { confirmar, useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({
    organizacaoId: { type: Number, required: true },
    contrato: { type: Object, default: null },
});
const { fechar } = useModal();
const c = props.contrato;

const f = reactive({
    produto: c?.produto || '', numero: c?.numero || '', valorMensal: valorParaInput(c?.valorMensal),
    valorInstalacao: valorParaInput(c?.valorInstalacao), quantidade: c ? Number(c.quantidade) : 1,
    dataInicio: paraInputData(c?.dataInicio), prazoMeses: c?.prazoMeses ?? '', renovacaoAutomatica: !!c?.renovacaoAutomatica,
    status: c?.status || 'ATIVO', dataFim: paraInputData(c?.dataFim), observacoes: c?.observacoes || '',
});

// Sugestões do Portfólio (quem não tem o módulo fica só com o texto livre; o nome igual liga ao produto sozinho).
const produtos = ref([]);
api.get('/api/produtos').then(lista => { produtos.value = lista; }).catch(() => { });

/** Prévia do vencimento (início + prazo), para a pessoa conferir antes de salvar. */
const vencimento = computed(() => {
    const meses = Number(f.prazoMeses);
    if (!f.dataInicio || !Number.isInteger(meses) || meses < 1) return null;
    const [a, m, dia] = f.dataInicio.split('-').map(Number);
    const fim = new Date(a, m - 1 + meses, 1);
    const ultimo = new Date(fim.getFullYear(), fim.getMonth() + 1, 0).getDate();   // 31/01 + 1 mês = 28/02
    const dois = n => String(n).padStart(2, '0');
    return `${fim.getFullYear()}-${dois(fim.getMonth() + 1)}-${dois(Math.min(dia, ultimo))}`;
});

async function salvar() {
    if (f.prazoMeses !== '' && f.prazoMeses != null && (!Number.isInteger(Number(f.prazoMeses)) || Number(f.prazoMeses) < 1)) {
        throw new Error('Prazo em meses inteiros (ex.: 12, 24, 36). Deixe vazio se não tiver prazo.');
    }
    const corpo = {
        produto: f.produto, numero: f.numero, valorMensal: lerValor(f.valorMensal), valorInstalacao: lerValor(f.valorInstalacao),
        quantidade: numOuNull(f.quantidade), dataInicio: f.dataInicio || null, prazoMeses: numOuNull(f.prazoMeses),
        renovacaoAutomatica: f.renovacaoAutomatica, status: f.status, dataFim: f.status === 'ATIVO' ? null : (f.dataFim || null),
        observacoes: f.observacoes,
    };
    if (c) await api.put('/api/contratos/' + c.id, corpo);
    else await api.post(`/api/organizacoes/${props.organizacaoId}/contratos`, corpo);
    aviso('Contrato salvo.');
    fechar(true);
}

async function excluir() {
    if (!await confirmar('Excluir contrato', `Excluir "${c.produto}"? Use só para cadastro errado: contrato que acabou deve ser encerrado ou cancelado, para ficar no histórico do cliente.`, 'Excluir', true)) return;
    try { await api.del('/api/contratos/' + c.id); aviso('Contrato excluído.'); fechar(true); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ c ? 'Editar contrato' : 'Novo contrato' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="ct-produto">Produto contratado</label><input id="ct-produto" v-model="f.produto" name="produto" maxlength="160" list="ct-produtos" required>
                    <datalist id="ct-produtos"><option v-for="p in produtos" :key="p.id" :value="p.nome" /></datalist></div>
                <div class="campo"><label for="ct-numero">Número do contrato</label><input id="ct-numero" v-model="f.numero" name="numero" maxlength="60"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="ct-mensal">Valor mensal (R$)</label><input id="ct-mensal" v-model="f.valorMensal" name="valorMensal" inputmode="decimal"></div>
                <div class="campo"><label for="ct-inst">Instalação / taxa inicial (R$)</label><input id="ct-inst" v-model="f.valorInstalacao" name="valorInstalacao" inputmode="decimal"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="ct-inicio">Data de ativação</label><input id="ct-inicio" v-model="f.dataInicio" name="dataInicio" type="date"></div>
                <div class="campo"><label for="ct-prazo">Prazo (meses)</label><input id="ct-prazo" v-model="f.prazoMeses" name="prazoMeses" type="number" min="1" max="600" step="1" inputmode="numeric" placeholder="ex.: 24"></div>
            </div>
            <label class="tipo" style="margin-bottom:4px"><input v-model="f.renovacaoAutomatica" type="checkbox" name="renovacaoAutomatica"><span>Renova sozinho ao fim do prazo</span></label>
            <small class="suave" style="display:block;margin-bottom:12px" data-previa>
                <template v-if="vencimento">{{ f.renovacaoAutomatica ? 'Primeiro ciclo até' : 'Vence em' }} {{ data(vencimento) }}.</template>
                <template v-else>Com a data de ativação e o prazo, o Vantia calcula o vencimento.</template>
            </small>
            <div class="grade-2 compacta">
                <div class="campo"><label for="ct-qtd">Quantidade</label><input id="ct-qtd" v-model="f.quantidade" name="quantidade" type="number" min="0.01" step="any" inputmode="decimal"></div>
                <div class="campo"><label for="ct-status">Status</label>
                    <select id="ct-status" v-model="f.status" name="status">
                        <option value="ATIVO">Ativo</option><option value="ENCERRADO">Encerrado (chegou ao fim)</option><option value="CANCELADO">Cancelado (o cliente saiu)</option>
                    </select></div>
            </div>
            <div v-if="f.status !== 'ATIVO'" class="campo"><label for="ct-fim">{{ f.status === 'CANCELADO' ? 'Cancelado em' : 'Encerrado em' }}</label>
                <input id="ct-fim" v-model="f.dataFim" name="dataFim" type="date">
                <small class="suave">Vazio = hoje.</small></div>
            <div class="campo"><label for="ct-obs">Observações</label><textarea id="ct-obs" v-model="f.observacoes" name="observacoes" maxlength="2000" rows="3"></textarea></div>
            <div class="botoes">
                <button v-if="c" class="botao secundario" type="button" style="margin-right:auto" @click="excluir">Excluir</button>
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
