<!-- Configurações > Pontuação de leads (#/configuracoes/pontuacao, admin e gestor): a nota de 0 a 100 de cada
     lead, por regras (sem IA). Cada regra que o lead atende soma ou tira pontos. (de telas/pontuacao.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });

const OPERADORES = { PREENCHIDO: 'está preenchido', IGUAL: 'é igual a', CONTEM: 'contém' };

const { regras, campos } = await api.get('/api/leads/pontuacao');

// Cada regra ganha uma `chave` só da tela para o v-for acompanhar a ordem.
let proxima = 0;
const comChave = r => ({
    chave: ++proxima,
    // Campo/condição que não existem mais caem na primeira opção, como o <select> antigo fazia.
    campo: campos.some(c => c.chave === r.campo) ? r.campo : campos[0]?.chave,
    operador: OPERADORES[r.operador] ? r.operador : 'PREENCHIDO',
    valor: r.valor || '', pontos: r.pontos,
});
const lista = ref(regras.map(comChave));

function adicionar() {
    lista.value.push(comChave({ campo: campos[0].chave, operador: 'CONTEM', valor: '', pontos: 10 }));
}
async function salvar() {
    const salvo = await api.put('/api/leads/pontuacao',
        lista.value.map(r => ({ campo: r.campo, operador: r.operador, valor: r.valor, pontos: Number(r.pontos) })));
    lista.value = salvo.map(comChave);
    aviso('Pontuação salva. As notas já valem para todos os leads.');
}
</script>

<template>
    <div class="cartao" style="max-width:880px">
        <h2>Pontuação de leads</h2>
        <p class="suave pequeno">A nota vai de 0 a 100 e aparece na lista de leads, que pode ser ordenada por ela. Exemplos:
            origem contém "Indicação" <strong>+40</strong>; e-mail preenchido <strong>+10</strong>; interesse contém "estudante" <strong>−30</strong>.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div data-regras>
                <template v-if="lista.length">
                    <div v-for="(r, i) in lista" :key="r.chave" class="linha-regra">
                        <span class="suave pequeno">Se</span>
                        <select v-model="r.campo" data-campo :aria-label="'Campo da regra ' + (i + 1)">
                            <option v-for="c in campos" :key="c.chave" :value="c.chave">{{ c.nome }}</option>
                        </select>
                        <select v-model="r.operador" data-op :aria-label="'Condição da regra ' + (i + 1)">
                            <option v-for="(n, k) in OPERADORES" :key="k" :value="k">{{ n }}</option>
                        </select>
                        <input v-model="r.valor" data-valor maxlength="120" placeholder="valor" :aria-label="'Valor da regra ' + (i + 1)" :disabled="r.operador === 'PREENCHIDO'">
                        <input v-model="r.pontos" data-pontos type="number" min="-100" max="100" :aria-label="'Pontos da regra ' + (i + 1)" class="pontos">
                        <span class="suave pequeno">pontos</span>
                        <button class="botao secundario mini" type="button" :aria-label="'Remover regra ' + (i + 1)" @click="lista.splice(i, 1)">Remover</button>
                    </div>
                </template>
                <div v-else class="vazio"><strong>Sem regras</strong>Os leads ficam sem nota até você criar a primeira regra.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                <button class="botao secundario" type="button" @click="adicionar">+ Regra</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar pontuação</button>
            </div>
        </Formulario>
    </div>
</template>
