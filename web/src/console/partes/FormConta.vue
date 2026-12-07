<!-- Editar plano e valor de uma conta (o antigo planoDaConta()): plano, limite de usuários, módulos extras, valor
     combinado e a anotação interna. Abrir com abrirModal(FormConta, { conta, planos }). Devolve true se salvou. -->
<script setup>
import { computed, reactive, ref, watch } from 'vue';
import { put } from '../api.js';
import { estado, numero, reais, valorCampo } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';
import Chips from './Chips.vue';

const props = defineProps({ conta: { type: Object, required: true }, planos: { type: Array, default: () => [] } });
const { fechar } = useModal();
const c = props.conta;

const f = reactive({
    // Conta sem plano (ou com um que não está na lista): a caixa de escolha começa no primeiro, como no navegador.
    planoId: props.planos.some(p => p.id === c.planoId) ? c.planoId : props.planos[0]?.id ?? '',
    maxUsuarios: c.maxUsuarios ?? '',
    valorCombinado: valorCampo(c.valorCombinado),
    observacao: c.observacao || '',
});

const plano = computed(() => props.planos.find(x => x.id === Number(f.planoId)));
const doPlano = computed(() => (plano.value ? plano.value.modulos : []));
/** Só se oferece como extra o que o plano escolhido não inclui. */
const disponiveis = computed(() => estado.modulos.filter(x => !doPlano.value.includes(x.chave)));
const extras = ref(c.extras.filter(k => disponiveis.value.some(x => x.chave === k)));
// Trocou o plano: os extras da conta deixam de valer e fica marcado só o que continua na lista.
watch(() => f.planoId, () => { extras.value = extras.value.filter(k => disponiveis.value.some(x => x.chave === k)); });

const marcados = computed(() => disponiveis.value.filter(x => extras.value.includes(x.chave)));
/** Preço de tabela com o que está marcado agora: plano + extras que têm preço. */
const tabela = computed(() => {
    let t = plano.value?.precoMensal != null ? Number(plano.value.precoMensal) : null;
    for (const x of marcados.value) if (x.precoMensal != null) t = (t || 0) + Number(x.precoMensal);
    return t == null ? 'sem preço definido' : reais(t);
});

async function salvar() {
    const valor = numero(f.valorCombinado);
    if (Number.isNaN(valor)) throw new Error('Valor combinado inválido. Ex.: 450 ou 450,00');
    await put('/contas/' + c.id, {
        planoId: Number(f.planoId), extras: marcados.value.map(x => x.chave),
        maxUsuarios: f.maxUsuarios ? Number(f.maxUsuarios) : null, observacao: f.observacao, valorCombinado: valor,
    });
    aviso('Plano e valor salvos. Os módulos valem na hora para o cliente.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>Editar {{ c.nome }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo">
                    <label for="p-plano">Plano</label>
                    <select id="p-plano" v-model="f.planoId" name="planoId">
                        <option v-for="p in planos" :key="p.id" :value="p.id">{{ p.nome }}{{ p.ativo ? '' : ' (inativo)' }}</option>
                    </select>
                </div>
                <div class="campo">
                    <label for="p-max">Limite de usuários ativos</label>
                    <input id="p-max" v-model="f.maxUsuarios" name="maxUsuarios" inputmode="numeric" placeholder="o do plano">
                    <div class="dica">Vazio = o limite do plano.</div>
                </div>
            </div>
            <div class="pequeno suave" style="margin-bottom:6px">O plano já inclui: <span><Chips :chaves="doPlano" /></span></div>
            <div class="suave pequeno" style="margin-bottom:6px">Módulos extras (além do plano):</div>
            <div class="caixas">
                <label v-for="x in disponiveis" :key="x.chave" class="tipo" :title="x.descricao">
                    <input v-model="extras" type="checkbox" :value="x.chave"><span>{{ x.nome }}{{ x.precoMensal != null ? ' · ' + reais(x.precoMensal) : '' }}</span>
                </label>
            </div>
            <div class="campo" style="margin-top:12px">
                <label for="p-valor">Valor combinado por mês (R$)</label>
                <input id="p-valor" v-model="f.valorCombinado" name="valorCombinado" inputmode="decimal" placeholder="preço de tabela">
                <div class="dica">Preço de tabela agora: <strong>{{ tabela }}</strong>. Preencha só se negociou outro valor (desconto, pacote).</div>
            </div>
            <div class="campo"><label for="p-obs">Anotação interna (o cliente não vê)</label><textarea id="p-obs" v-model="f.observacao" name="observacao" rows="3" maxlength="1000"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
