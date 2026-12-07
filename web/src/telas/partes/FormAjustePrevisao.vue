<!-- Modal "Ajustar previsão" de um vendedor no mês (o antigo formAjuste de telas/previsao.js).
     Abra com abrirModal(FormAjustePrevisao, { mes: '2026-12', linha }) — `linha` é a linha do vendedor em /api/previsao.
     Devolve true se o ajuste foi salvo ou removido; false se cancelou. -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import { reais, lerValor, valorParaInput } from '@/util/formato.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({
    mes: { type: String, required: true },
    linha: { type: Object, required: true },
});
const { fechar } = useModal();
const l = props.linha;
const url = `/api/previsao/${props.mes}/ajustes/${l.vendedor.id}`;
const f = reactive({ valor: valorParaInput(l.ajuste), observacao: l.observacaoAjuste || '' });

async function remover() {
    try { await api.put(url, { valor: null }); fechar(true); aviso('Ajuste removido.'); }
    catch (e) { aviso(e.message, 'erro'); }
}
async function salvar() {
    const valor = lerValor(f.valor);
    if (valor == null) throw new Error('Informe o valor do ajuste.');
    await api.put(url, { valor, observacao: f.observacao });
    fechar(true);
    aviso('Previsão ajustada.');
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>Ajustar previsão · {{ l.vendedor.nome }}</h2>
        <p class="suave">Calculado: {{ reais(l.previsao) }} (ganho {{ reais(l.ganho) }} + compromisso {{ reais(l.compromisso) }}).
            O ajuste substitui o calculado no total do mês.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="aj-valor">Previsão que você acredita (R$)</label>
                <input id="aj-valor" v-model="f.valor" name="valor" inputmode="decimal" :placeholder="valorParaInput(l.previsao)"></div>
            <div class="campo"><label for="aj-obs">Por quê?</label>
                <input id="aj-obs" v-model="f.observacao" name="observacao" maxlength="300" placeholder="Ex.: o Hotel Azul deve escorregar para o mês que vem"></div>
            <div class="botoes">
                <button v-if="l.ajuste != null" class="botao secundario" type="button" @click="remover">Voltar ao calculado</button>
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar ajuste</button>
            </div>
        </Formulario>
    </Modal>
</template>
