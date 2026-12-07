<!-- Campo com busca no servidor e lista de sugestões (os antigos campoBusca + ligarBuscas).

         const empresa = ref(op?.organizacao ?? null);            // { id, nome } ou null
         <CampoBusca v-model="empresa" nome="organizacaoId" tipo="organizacoes" rotulo="Empresa" />
         ... organizacaoId: empresa.value?.id ?? null

     tipo: 'organizacoes' | 'contatos' (busca em /api/{tipo}?q=...). `nome` só forma o id do campo ("b-" + nome).
     O v-model só muda quando a pessoa escolhe um item da lista (ou apaga o texto: vira null). Saiu do campo sem
     escolher: o texto volta para o último escolhido. Trocar o v-model por fora (ex.: depois de cadastrar um
     cliente) atualiza o texto. Evento @escolheu({ id, nome }) quando um item é escolhido. -->
<script setup>
import { ref, watch } from 'vue';
import { api } from '../api.js';

const props = defineProps({
    modelValue: { type: Object, default: null },
    nome: { type: String, required: true },
    tipo: { type: String, required: true },
    rotulo: { type: String, required: true },
    dica: { type: String, default: '' },
});
const emit = defineEmits(['update:modelValue', 'escolheu']);

const caixa = ref(null);
const campo = ref(null);
const lista = ref(null);
const texto = ref(props.modelValue?.nome || '');
const itens = ref([]);
const aberta = ref(false);
let nomeEscolhido = texto.value;
let relogio, ultimo = 0;

watch(() => props.modelValue, v => { texto.value = nomeEscolhido = v?.nome || ''; });

function fechar() { aberta.value = false; }

function escolher(i) {
    texto.value = nomeEscolhido = i.nome;
    fechar();
    const escolhido = { id: i.id, nome: i.nome };
    emit('update:modelValue', escolhido);
    emit('escolheu', escolhido);
}

async function buscar() {
    const minha = ++ultimo;
    const r = await api.get(`/api/${props.tipo}?q=${encodeURIComponent(texto.value)}`).catch(() => null);
    if (minha !== ultimo || !r) return;
    itens.value = r.itens.slice(0, 8);
    aberta.value = true;
}
function agendar(ms) { clearTimeout(relogio); relogio = setTimeout(buscar, ms); }

function digitou(e) {
    texto.value = e.target.value;
    if (texto.value.trim() === '') { nomeEscolhido = ''; if (props.modelValue) emit('update:modelValue', null); }
    agendar(200);
}
function teclaNoCampo(e) {
    // Esc com a lista aberta fecha só a lista (não o modal em volta).
    if (e.key === 'Escape' && aberta.value) { e.stopPropagation(); fechar(); }
    if (e.key === 'ArrowDown') { lista.value?.querySelector('button')?.focus(); e.preventDefault(); }
}
function teclaNaLista(e) {
    const b = e.target.closest('button'); if (!b) return;
    if (e.key === 'ArrowDown') { (b.nextElementSibling || b).focus(); e.preventDefault(); }
    if (e.key === 'ArrowUp') { (b.previousElementSibling || campo.value).focus(); e.preventDefault(); }
}
// Saiu do campo sem escolher da lista: volta para o último escolhido.
function saiu() {
    setTimeout(() => {
        if (!caixa.value || caixa.value.contains(document.activeElement)) return;
        fechar();
        if (texto.value !== nomeEscolhido) texto.value = nomeEscolhido;
    }, 0);
}
</script>

<template>
    <div ref="caixa" class="campo campo-busca" :data-busca="tipo" :data-nome="nome" @focusout="saiu">
        <label :for="'b-' + nome">{{ rotulo }}</label>
        <input :id="'b-' + nome" ref="campo" :value="texto" type="text" autocomplete="off" placeholder="Digite para buscar"
               role="combobox" :aria-expanded="aberta ? 'true' : 'false'" aria-autocomplete="list"
               @input="digitou" @focus="agendar(0)" @keydown="teclaNoCampo">
        <div v-show="aberta" ref="lista" class="busca-lista" role="listbox" @keydown="teclaNaLista" @mousedown.prevent>
            <template v-if="itens.length">
                <button v-for="i in itens" :key="i.id" type="button" role="option" @click="escolher(i)">{{ i.nome }}<span
                    v-if="i.organizacao" class="suave pequeno"> · {{ i.organizacao.nome }}</span></button>
            </template>
            <div v-else class="suave pequeno" style="padding:8px 12px">Nada encontrado.</div>
        </div>
        <div v-if="dica" class="dica">{{ dica }}</div>
    </div>
</template>
