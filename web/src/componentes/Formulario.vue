<!-- <form novalidate> padrão: caixa de erro (.erro-form) no começo, botão desabilitado enquanto envia e a ação só
     segue se der certo — o par do antigo `aoEnviar(form, acao)`.

         <Formulario :acao="salvar" v-slot="{ enviando }">
             <div class="campo"><label for="x-nome">Nome</label><input id="x-nome" v-model="f.nome" maxlength="120" required></div>
             <div class="botoes"><button class="botao" type="submit" :disabled="enviando">Salvar</button></div>
         </Formulario>

     acao: função (pode ser async). Se lançar erro, a mensagem aparece na caixa; valide com `throw new Error('...')`.
     Classes e atributos extras (class="cartao form-pagina", style) vão para o <form>.
     Se a caixa de erro não for o primeiro filho do <form> (ex.: vem depois de um <h1>), use useEnvio() direto
     (util/envio.js) e escreva o <form> na mão. -->
<script setup>
import { useEnvio } from '../util/envio.js';

const props = defineProps({
    acao: { type: Function, required: true },
    /** Sem .erro-form: o erro sai como aviso no canto da tela. */
    semCaixa: Boolean,
});
const { enviando, erro, enviar } = useEnvio({ semCaixa: props.semCaixa });
</script>

<template>
    <form novalidate @submit.prevent="enviar(acao)">
        <div v-if="!semCaixa" class="erro-form" role="alert">{{ erro }}</div>
        <slot :enviando="enviando" :erro="erro" />
    </form>
</template>
