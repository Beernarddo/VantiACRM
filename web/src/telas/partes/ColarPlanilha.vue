<!-- Modal "Colar planilha inteira" do editor de tabela de preço: a 1ª linha vira o nome das colunas e o tipo é adivinhado.
     (o antigo `colarTudo` de telas/tabelas-preco.js)   abrirModal(ColarPlanilha) -> { colunas, linhas } | null -->
<script setup>
import { ref } from 'vue';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import { adivinharTipo, lerColado } from './tabelas-preco.js';

const { fechar } = useModal();
const texto = ref('');
const EXEMPLO = 'Produto\tMensal 12m\tMensal 24m\nLink 500 MB\t1.500,00\t1.350,00';

function usar() {
    const m = lerColado(texto.value || '');
    if (m.length < 1 || !m[0].some(c => c.trim())) throw new Error('Cole a planilha com a linha de cabeçalho.');
    const larg = Math.max(...m.map(l => l.length));
    const cab = Array.from({ length: larg }, (_, j) => (m[0][j] || '').trim() || 'Coluna ' + (j + 1));
    const usados = new Set();
    const nomes = cab.map(n => { let x = n, k = 2; while (usados.has(x.toLowerCase())) x = `${n} ${k++}`; usados.add(x.toLowerCase()); return x.slice(0, 60); });
    const corpo = m.slice(1).map(l => Array.from({ length: larg }, (_, j) => (l[j] || '').trim())).filter(l => l.some(Boolean));
    fechar({ colunas: nomes.map((n, j) => ({ nome: n, tipo: adivinharTipo(n, corpo.map(l => l[j])) })), linhas: corpo });
}
</script>

<template>
    <Modal>
        <h2>Colar planilha inteira</h2>
        <p class="suave">No Excel ou no Google Planilhas, selecione a tabela <strong>com o cabeçalho</strong>, copie (Ctrl+C) e cole aqui. Isso substitui o que está na tabela.</p>
        <Formulario :acao="usar" v-slot="{ enviando }">
            <div class="campo"><label for="tp-colar">Planilha</label><textarea id="tp-colar" v-model="texto" name="texto" rows="10" class="mono" :placeholder="EXEMPLO"></textarea></div>
            <div class="botoes"><button class="botao secundario" type="button" @click="fechar()">Cancelar</button><button class="botao" type="submit" :disabled="enviando">Usar estes dados</button></div>
        </Formulario>
    </Modal>
</template>
