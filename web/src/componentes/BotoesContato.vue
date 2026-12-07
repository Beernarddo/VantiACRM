<!-- Botões ligar / WhatsApp / e-mail de um contato (o antigo botoesContato). Não tem elemento em volta:
     ponha dentro de <div class="acoes-contato">, como antes.

         <div class="acoes-contato"><BotoesContato :contato="c" /></div>

     Sem ouvir nada, os links funcionam sozinhos (tel:, wa.me, mailto:). Para agir no clique (a ficha do cliente
     abre o "Enviar mensagem" ou o "Registrar contato"), ouça @acao:

         <BotoesContato :contato="c" @acao="(tipo, destino, ev) => aoContatar(c, tipo, destino, ev)" />

     tipo: 'Telefone' | 'WhatsApp' | 'E-mail'; destino: o número ou e-mail; ev: o clique (ev.preventDefault()
     impede o link de abrir, como a ficha antiga fazia para WhatsApp e E-mail). -->
<script setup>
import { digitos, ehCelular, linkWhats } from '../util/formato.js';

defineProps({
    /** { celular, telefone, ramal, email } — qualquer objeto com esses campos (contato, lead...). */
    contato: { type: Object, required: true },
});
defineEmits(['acao']);
</script>

<template>
    <a v-if="contato.celular" class="botao secundario mini" :href="'tel:' + digitos(contato.celular)" title="Ligar"
       @click="$emit('acao', 'Telefone', contato.celular, $event)">📞 {{ contato.celular }}</a>
    <a v-if="contato.celular && ehCelular(contato.celular)" class="botao secundario mini" :href="linkWhats(contato.celular)" target="_blank" rel="noopener"
       data-acao-contato="WhatsApp" :data-destino="contato.celular" @click="$emit('acao', 'WhatsApp', contato.celular, $event)">WhatsApp</a>
    <a v-if="contato.telefone" class="botao secundario mini" :href="'tel:' + digitos(contato.telefone)" title="Ligar"
       @click="$emit('acao', 'Telefone', contato.telefone, $event)">📞 {{ contato.telefone }}{{ contato.ramal ? ' r. ' + contato.ramal : '' }}</a>
    <a v-if="contato.telefone && !contato.celular && ehCelular(contato.telefone)" class="botao secundario mini" :href="linkWhats(contato.telefone)" target="_blank" rel="noopener"
       data-acao-contato="WhatsApp" :data-destino="contato.telefone" @click="$emit('acao', 'WhatsApp', contato.telefone, $event)">WhatsApp</a>
    <a v-if="contato.email" class="botao secundario mini" :href="'mailto:' + contato.email"
       data-acao-contato="E-mail" :data-destino="contato.email" @click="$emit('acao', 'E-mail', contato.email, $event)">✉ {{ contato.email }}</a>
</template>
