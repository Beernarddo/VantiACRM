<!-- No celular, quando o navegador deixa instalar, aparece um aviso uma única vez (o botão fica em Meu perfil). -->
<script setup>
import { onMounted, onUnmounted, ref } from 'vue';
import { sessao } from '../api.js';
import { instalar, podeInstalar, quandoMudar } from '../util/instalar.js';

const CHAVE = 'vantia.instalar.dispensado';
const visivel = ref(false);

function conferir() {
    let dispensado = false;
    try { dispensado = !!localStorage.getItem(CHAVE); } catch { }
    visivel.value = podeInstalar() && !dispensado && matchMedia('(max-width: 760px)').matches && !!sessao.token();
}
function fechar() {
    try { localStorage.setItem(CHAVE, '1'); } catch { }
    visivel.value = false;
}
async function sim() { fechar(); await instalar(); }

let parar = () => { };
onMounted(() => { parar = quandoMudar(conferir); conferir(); });
onUnmounted(() => parar());
</script>

<template>
    <div v-if="visivel" class="aviso-instalar" role="dialog" aria-label="Instalar o app">
        <span>Instale o Vantia no celular para abrir mais rápido e receber avisos.</span>
        <button class="botao mini" type="button" @click="sim">Instalar</button>
        <button class="botao secundario mini" type="button" @click="fechar">Agora não</button>
    </div>
</template>
