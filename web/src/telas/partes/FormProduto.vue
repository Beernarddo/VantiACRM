<!-- Modal "Novo produto" / "Editar produto" do Portfólio (o antigo formProduto de telas/portfolio.js).
     abrirModal(FormProduto, { produto }) -> true se salvou | false -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { lerValor, valorParaInput } from '@/util/formato.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ produto: { type: Object, default: null } });
const { fechar } = useModal();
const p = props.produto;

const f = reactive({
    nome: p?.nome || '', codigo: p?.codigo || '', precoMensal: valorParaInput(p?.precoMensal), precoInstalacao: valorParaInput(p?.precoInstalacao),
    unidade: p?.unidade || '', descricao: p?.descricao || '', ativo: p ? !!p.ativo : true,
});

// Como o produto é cobrado. "Uma vez" guarda o preço no campo de valor único (o mesmo da instalação) e sem mensalidade:
// assim propostas, totais e metas continuam somando certo, seja qual for o produto.
const temMensal = Number(p?.precoMensal) > 0, temUnico = Number(p?.precoInstalacao) > 0;
const cobranca = ref(p && !temMensal && temUnico ? 'UNICA' : 'MENSAL');
const comInstalacao = ref(!!p && temMensal && temUnico);

async function salvar() {
    const mensal = cobranca.value === 'MENSAL';
    const corpo = { nome: f.nome, codigo: f.codigo, descricao: f.descricao, unidade: f.unidade,
        precoMensal: mensal ? lerValor(f.precoMensal) : null,
        precoInstalacao: mensal && !comInstalacao.value ? null : lerValor(f.precoInstalacao), ativo: p ? f.ativo : true };
    if (p) await api.put('/api/produtos/' + p.id, corpo); else await api.post('/api/produtos', corpo);
    aviso('Produto salvo.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ p ? 'Editar produto' : 'Novo produto' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="pr-nome">Nome</label><input id="pr-nome" v-model="f.nome" name="nome" maxlength="120" required></div>
                <div class="campo"><label for="pr-cod">Código</label><input id="pr-cod" v-model="f.codigo" name="codigo" maxlength="40"></div>
            </div>
            <div class="campo">
                <span class="rotulo">Como é cobrado</span>
                <div class="abas-pilula" role="radiogroup" aria-label="Como é cobrado">
                    <button type="button" role="radio" data-cobranca="MENSAL" :aria-checked="cobranca === 'MENSAL'" :aria-selected="cobranca === 'MENSAL'" @click="cobranca = 'MENSAL'">Todo mês</button>
                    <button type="button" role="radio" data-cobranca="UNICA" :aria-checked="cobranca === 'UNICA'" :aria-selected="cobranca === 'UNICA'" @click="cobranca = 'UNICA'">Uma vez só</button>
                </div>
                <small class="suave" style="display:block;margin-top:-8px">{{ cobranca === 'MENSAL' ? 'Assinatura, plano ou serviço recorrente.' : 'Venda avulsa: mercadoria, projeto, licença paga uma única vez.' }}</small>
            </div>
            <div class="grade-2 compacta">
                <div v-if="cobranca === 'MENSAL'" class="campo"><label for="pr-mens">Preço mensal (R$)</label><input id="pr-mens" v-model="f.precoMensal" name="precoMensal" inputmode="decimal"></div>
                <div v-else class="campo"><label for="pr-inst">Preço (R$)</label><input id="pr-inst" v-model="f.precoInstalacao" name="precoInstalacao" inputmode="decimal"></div>
                <div class="campo"><label for="pr-un">Unidade</label><input id="pr-un" v-model="f.unidade" name="unidade" maxlength="20" list="pr-uns">
                    <datalist id="pr-uns"><option>unidade</option><option>licença</option><option>linha</option><option>ramal</option><option>hora</option><option>caixa</option><option>kg</option></datalist></div>
            </div>
            <template v-if="cobranca === 'MENSAL'">
                <label class="tipo" style="margin-bottom:12px"><input v-model="comInstalacao" type="checkbox" name="comInstalacao"><span>Cobra instalação ou taxa inicial</span></label>
                <div v-if="comInstalacao" class="campo"><label for="pr-inst">Instalação / taxa inicial (R$)</label><input id="pr-inst" v-model="f.precoInstalacao" name="precoInstalacao" inputmode="decimal"></div>
            </template>
            <div class="campo"><label for="pr-desc">Descrição</label><textarea id="pr-desc" v-model="f.descricao" name="descricao" maxlength="1000" rows="3"></textarea></div>
            <label v-if="p" class="tipo" style="margin-bottom:12px"><input v-model="f.ativo" type="checkbox" name="ativo"><span>À venda (ativo)</span></label>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
