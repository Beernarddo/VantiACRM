<!-- Uma conta nas listas do painel (o antigo linhaConta()): nome com link, o que vier no slot (selo e detalhe)
     e a linha de plano e último acesso. Vai dentro de <ul class="lista-contas">. -->
<script setup>
import { dataHora } from '../../util/formato.js';

defineProps({ conta: { type: Object, required: true } });
</script>

<template>
    <li>
        <a :href="'#/contas/' + conta.id"><strong>{{ conta.nome }}</strong></a>{{ ' ' }}<slot />
        <div class="suave pequeno">{{ conta.plano || 'sem plano' }} · {{ conta.ultimoAcesso ? 'último acesso ' + dataHora(conta.ultimoAcesso) : 'ninguém entrou ainda' }}</div>
    </li>
</template>
