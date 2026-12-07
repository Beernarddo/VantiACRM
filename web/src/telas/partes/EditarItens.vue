<!-- Editor dos itens da proposta (o antigo editarItens de telas/oportunidade.js): produto do catálogo (preço de
     tabela) ou item avulso, com total ao vivo. "+ Da tabela de preço" abre o painel partes/EscolherDaTabela.vue.

         if (await abrirModal(EditarItens, { id, atual: itens })) recarregar();

     `atual` é a resposta de /api/oportunidades/{id}/itens. Devolve true se salvou; false se cancelou. -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import { reais } from '@/util/formato.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import EscolherDaTabela from './EscolherDaTabela.vue';

const props = defineProps({
    id: { type: Number, required: true },
    atual: { type: Object, required: true },
});
const { fechar } = useModal();

const produtos = await api.get('/api/produtos');

// Os campos de número ficam como texto (o que a pessoa digita); `num` lê "1.234,56" ou "1234.56".
const num = v => { const s = String(v ?? '').trim(); const n = Number(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s); return Number.isFinite(n) ? n : 0; };
let proxima = 0;
const linha = i => ({
    // Produto que saiu do catálogo vira item avulso (o antigo também perdia o vínculo ao ler o <select>).
    chave: ++proxima, produtoId: produtos.some(p => p.id === i.produtoId) ? i.produtoId : null, descricao: i.descricao || '', quantidade: String(Number(i.quantidade)),
    precoMensal: String(Number(i.precoMensal)), precoInstalacao: String(Number(i.precoInstalacao)), descontoPct: String(Number(i.descontoPct)),
});
const vazio = () => ({ produtoId: null, descricao: '', quantidade: 1, precoMensal: 0, precoInstalacao: 0, descontoPct: 0 });
/** A linha como vai para o servidor (e para as contas). */
const lida = x => ({
    produtoId: x.produtoId ? Number(x.produtoId) : null, descricao: x.descricao, quantidade: num(x.quantidade),
    precoMensal: num(x.precoMensal), precoInstalacao: num(x.precoInstalacao), descontoPct: num(x.descontoPct),
});

const linhas = reactive(props.atual.itens.map(linha));
if (!linhas.length) linhas.push(linha(vazio()));
const prazo = ref(props.atual.prazoMeses || 12);
const painelAberto = ref(false);

const total = computed(() => {
    const meses = Number(prazo.value) || 12;
    const lidas = linhas.map(lida);
    const m = lidas.reduce((s, x) => s + x.quantidade * x.precoMensal * (1 - x.descontoPct / 100), 0);
    // Item avulso (sem mensalidade): o desconto incide no valor único. (mesma regra do servidor)
    const ins = lidas.reduce((s, x) => s + x.quantidade * x.precoInstalacao * (x.precoMensal ? 1 : 1 - x.descontoPct / 100), 0);
    if (!m) return reais(ins) + (ins ? ' (pagamento único)' : '');
    return reais(m) + '/mês · ' + reais(m * meses + ins) + ' no contrato';
});

/** Escolheu um produto do catálogo: traz a descrição e os preços de tabela. */
function escolheuProduto(x) {
    const p = produtos.find(y => y.id === x.produtoId);
    if (p) Object.assign(x, { descricao: p.nome, precoMensal: String(Number(p.precoMensal || 0)), precoInstalacao: String(Number(p.precoInstalacao || 0)) });
}

function daTabela(item) {
    const u = linhas.length === 1 ? lida(linhas[0]) : null;
    if (u && !u.produtoId && !u.descricao.trim() && !u.precoMensal) linhas.splice(0, 1);
    linhas.push(linha({ ...vazio(), ...item }));
    aviso('Item adicionado: ' + item.descricao);
}

async function salvar() {
    await api.put('/api/oportunidades/' + props.id + '/itens', {
        prazoMeses: Number(prazo.value) || 12,
        itens: linhas.map(lida).filter(x => x.produtoId || x.descricao.trim()),
    });
    fechar(true);
    aviso('Proposta atualizada.');
}
</script>

<template>
    <Modal largo :cancelado="false">
        <h2>Itens da proposta</h2>
        <Formulario class="editor-itens" :acao="salvar" v-slot="{ enviando }">
            <div data-linhas>
                <div v-for="(x, i) in linhas" :key="x.chave" class="linha-item">
                    <div class="campo"><label :for="'it-prod-' + x.chave">Produto</label><select :id="'it-prod-' + x.chave" v-model="x.produtoId" data-produto @change="escolheuProduto(x)">
                        <option :value="null">Item avulso</option>
                        <option v-for="p in produtos" :key="p.id" :value="p.id">{{ p.nome }}</option></select></div>
                    <div class="campo"><label :for="'it-desc-' + x.chave">Descrição</label><input :id="'it-desc-' + x.chave" v-model="x.descricao" data-desc maxlength="160"></div>
                    <div class="campo"><label :for="'it-qtd-' + x.chave">Qtd.</label><input :id="'it-qtd-' + x.chave" v-model="x.quantidade" data-qtd inputmode="decimal"></div>
                    <div class="campo"><label :for="'it-mens-' + x.chave">Mensal (R$)</label><input :id="'it-mens-' + x.chave" v-model="x.precoMensal" data-mens inputmode="decimal"></div>
                    <div class="campo"><label :for="'it-inst-' + x.chave">Único / instalação</label><input :id="'it-inst-' + x.chave" v-model="x.precoInstalacao" data-inst inputmode="decimal"></div>
                    <div class="campo"><label :for="'it-desco-' + x.chave">Desc. %</label><input :id="'it-desco-' + x.chave" v-model="x.descontoPct" data-desco inputmode="decimal"></div>
                    <button class="botao perigo mini" type="button" aria-label="Remover item" @click="linhas.splice(i, 1)">×</button>
                </div>
            </div>
            <button class="botao secundario mini" type="button" @click="linhas.push(linha(vazio()))">+ Item</button>
            <button class="botao secundario mini" type="button" @click="painelAberto = !painelAberto">+ Da tabela de preço</button>
            <div class="painel-tabela" :hidden="!painelAberto"><EscolherDaTabela v-if="painelAberto" @adicionar="daTabela" /></div>
            <div class="grade-2 compacta" style="margin-top:12px">
                <div class="campo"><label for="it-prazo">Prazo do contrato (meses)</label><input id="it-prazo" v-model="prazo" type="number" min="1" max="120"></div>
                <div class="campo"><span class="rotulo">Total</span><strong data-total>{{ total }}</strong></div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar e recalcular valores</button>
            </div>
        </Formulario>
    </Modal>
</template>
