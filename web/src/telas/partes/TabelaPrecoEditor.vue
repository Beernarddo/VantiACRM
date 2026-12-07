<!-- Planilha de edição de uma tabela de preço: colunas e linhas livres, Enter desce, dá para colar do Excel.
     (o antigo `editor` de telas/tabelas-preco.js; usado por TabelaPreco.vue)

         <TabelaPrecoEditor :original="tabela" @cancelar="..." @salva="tabelaSalva => ..." /> -->
<script setup>
import { computed, nextTick, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { abrirModal } from '@/util/modais.js';
import { TIPOS, lerColado } from './tabelas-preco.js';
import ColarPlanilha from './ColarPlanilha.vue';

const props = defineProps({ original: { type: Object, required: true } });
const emit = defineEmits(['cancelar', 'salva']);

const o = props.original;
const t = reactive({
    id: o.id, nome: o.nome, descricao: o.descricao || '',
    colunas: o.colunas.map(c => ({ ...c })),
    linhas: o.linhas.map(l => o.colunas.map((c, i) => l[i] ?? '')),
});
const linhaVazia = () => t.colunas.map(() => '');
if (!t.linhas.length) t.linhas.push(linhaVazia());

const caixa = ref(null);
const campoNome = ref(null);
const caixaErro = ref(null);
const erro = ref('');
const salvando = ref(false);
const contagem = computed(() => `${t.colunas.length} coluna(s) · ${t.linhas.length} linha(s)`);

async function focar(i, j) {
    await nextTick();
    caixa.value?.querySelector(`[data-cel="${i},${j}"]`)?.focus();
}
function novaColuna() {
    t.colunas.push({ nome: 'Coluna ' + (t.colunas.length + 1), tipo: 'TEXTO' });
    t.linhas.forEach(l => l.push(''));
}

async function adicionarColuna() {
    novaColuna();
    await nextTick();
    caixa.value?.querySelector(`[data-col-nome="${t.colunas.length - 1}"]`)?.select();
}
function adicionarLinha() {
    t.linhas.push(linhaVazia());
    focar(t.linhas.length - 1, 0);
}
function removerColuna(j) {
    t.colunas.splice(j, 1);
    t.linhas.forEach(l => l.splice(j, 1));
}
function removerLinha(i) {
    t.linhas.splice(i, 1);
    if (!t.linhas.length) t.linhas.push(linhaVazia());
}

// Enter desce para a linha de baixo (e cria uma nova no fim), como na planilha.
function descer(i, j) {
    if (i + 1 >= t.linhas.length) t.linhas.push(linhaVazia());
    focar(i + 1, j);
}

// Colar várias células do Excel a partir da célula clicada.
function colar(e, i0, j0) {
    const texto = e.clipboardData.getData('text/plain');
    if (!/[\t\n]/.test(texto.replace(/\n$/, ''))) return; // valor simples: colagem normal
    e.preventDefault();
    const m = lerColado(texto);
    const larg = Math.max(...m.map(l => l.length));
    while (t.colunas.length < j0 + larg) novaColuna();
    while (t.linhas.length < i0 + m.length) t.linhas.push(linhaVazia());
    m.forEach((l, di) => l.forEach((v, dj) => { t.linhas[i0 + di][j0 + dj] = v.trim(); }));
    focar(i0, j0);
    aviso(`${m.length} linha(s) coladas.`);
}

/** "Colar planilha inteira": a 1ª linha vira o nome das colunas e o tipo é adivinhado. */
async function colarTudo() {
    const r = await abrirModal(ColarPlanilha);
    if (!r) return;
    t.colunas = r.colunas;
    t.linhas = r.linhas.length ? r.linhas : [r.colunas.map(() => '')];
    aviso(`${r.linhas.length} linha(s) e ${r.colunas.length} coluna(s). Confira os tipos das colunas e salve.`);
}

async function salvar() {
    erro.value = '';
    const corpo = { nome: t.nome, descricao: t.descricao, colunas: t.colunas, linhas: t.linhas };
    if (!corpo.nome.trim()) { erro.value = 'Dê um nome para a tabela.'; campoNome.value?.focus(); return; }
    salvando.value = true;
    try {
        const salva = t.id ? await api.put('/api/tabelas-preco/' + t.id, corpo) : await api.post('/api/tabelas-preco', corpo);
        aviso('Tabela salva.');
        emit('salva', salva);
    } catch (err) {
        erro.value = err.message;
        await nextTick();
        caixaErro.value?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    } finally { salvando.value = false; }
}
</script>

<template>
    <a class="voltar" href="#/portfolio/tabelas">← Tabelas de preço</a>
    <div class="cabecalho">
        <div><h1>{{ t.id ? 'Editar tabela de preço' : 'Nova tabela de preço' }}</h1>
            <p class="suave">Escreva como numa planilha. Dica: copie as células no Excel e cole em qualquer célula daqui (Ctrl+V).</p></div>
        <div class="acoes-ficha">
            <button class="botao secundario" type="button" @click="emit('cancelar')">Cancelar</button>
            <button class="botao" type="button" :disabled="salvando" @click="salvar">Salvar tabela</button>
        </div>
    </div>
    <div ref="caixaErro" class="erro-form" role="alert">{{ erro }}</div>
    <section class="cartao">
        <div class="grade-2 compacta">
            <div class="campo"><label for="tp-nome">Nome da tabela</label><input id="tp-nome" ref="campoNome" v-model="t.nome" maxlength="120" placeholder="Ex.: Links dedicados – dezembro"></div>
            <div class="campo"><label for="tp-desc">Descrição (opcional)</label><input id="tp-desc" v-model="t.descricao" maxlength="1000" placeholder="Ex.: Válida para novos contratos"></div>
        </div>
        <div class="barra-planilha">
            <button class="botao secundario mini" type="button" @click="adicionarColuna">+ Coluna</button>
            <button class="botao secundario mini" type="button" @click="adicionarLinha">+ Linha</button>
            <button class="botao secundario mini" type="button" @click="colarTudo">Colar planilha inteira</button>
            <span class="suave pequeno">{{ contagem }}</span>
        </div>
        <div ref="caixa" class="tabela-rolagem alta">
            <table class="planilha">
                <thead><tr><th class="num-linha">#</th>
                    <th v-for="(c, j) in t.colunas" :key="j"><div class="cab-coluna">
                        <input v-model="c.nome" :data-col-nome="j" maxlength="60" :aria-label="'Nome da coluna ' + (j + 1)">
                        <select v-model="c.tipo" :aria-label="'Tipo da coluna ' + (j + 1)">
                            <option v-for="(n, k) in TIPOS" :key="k" :value="k">{{ n }}</option>
                        </select>
                        <button v-if="t.colunas.length > 1" class="link perigo" type="button" :aria-label="'Remover coluna ' + c.nome" title="Remover coluna" @click="removerColuna(j)">×</button>
                    </div></th>
                    <th></th></tr></thead>
                <tbody><tr v-for="(l, i) in t.linhas" :key="i">
                    <td class="num-linha">{{ i + 1 }}</td>
                    <td v-for="(c, j) in t.colunas" :key="j"><input v-model="l[j]" :data-cel="i + ',' + j" maxlength="300" :class="{ num: c.tipo !== 'TEXTO' }"
                        :aria-label="c.nome + ', linha ' + (i + 1)" @keydown.enter.prevent="descer(i, j)" @paste="colar($event, i, j)"></td>
                    <td><button class="link perigo" type="button" :aria-label="'Remover linha ' + (i + 1)" title="Remover linha" @click="removerLinha(i)">×</button></td>
                </tr></tbody>
            </table>
        </div>
    </section>
</template>
