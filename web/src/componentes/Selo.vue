<!-- Selos coloridos das listas e fichas (os antigos seloSituacao, seloFarol, seloLead, seloStatus e notaLead).

         <Selo tipo="situacao" :valor="o.situacao" />     PROSPECT | CLIENTE | INATIVO
         <Selo tipo="farol" :valor="o.farol" />           nome do farol (ou vazio: "sem farol")
         <Selo tipo="lead" :valor="l.status" />           NOVO | EM_CONTATO | QUALIFICADO | CONVERTIDO | DESCARTADO
         <Selo tipo="status" :valor="o.status" />         ABERTA | GANHA | PERDIDA
         <Selo tipo="nota" :valor="l.pontuacao" />        0 a 100 (ou vazio: "—") -->
<script setup>
import { SITUACAO, STATUS_LEAD } from '../util/formato.js';

defineProps({
    tipo: { type: String, required: true, validator: t => ['situacao', 'farol', 'lead', 'status', 'nota'].includes(t) },
    valor: { type: [String, Number], default: null },
});
</script>

<template>
    <span v-if="tipo === 'situacao'" class="selo" :class="valor === 'CLIENTE' ? 'verde' : valor === 'INATIVO' ? 'cinza' : 'azul'">{{ SITUACAO[valor] || valor }}</span>

    <template v-else-if="tipo === 'farol'">
        <span v-if="valor" class="farol" :class="'farol-' + String(valor).toLowerCase()"><span class="bolinha" aria-hidden="true"></span>{{ valor }}</span>
        <span v-else class="suave">sem farol</span>
    </template>

    <span v-else-if="tipo === 'lead'" class="selo"
          :class="valor === 'CONVERTIDO' ? 'verde' : valor === 'DESCARTADO' ? 'cinza' : valor === 'QUALIFICADO' ? 'azul' : valor === 'NOVO' ? 'ambar' : ''">{{ STATUS_LEAD[valor] }}</span>

    <template v-else-if="tipo === 'status'">
        <span v-if="valor === 'GANHA'" class="selo verde">Ganha</span>
        <span v-else-if="valor === 'PERDIDA'" class="selo vermelho">Perdida</span>
        <span v-else class="selo">Aberta</span>
    </template>

    <template v-else-if="tipo === 'nota'">
        <!-- Nota do lead: verde a partir de 70, âmbar de 40 a 69, cinza abaixo. -->
        <span v-if="valor == null" class="suave">—</span>
        <span v-else class="selo nota" :class="valor >= 70 ? 'verde' : valor >= 40 ? 'ambar' : 'cinza'" :title="`Nota ${valor} de 100`">{{ valor }}</span>
    </template>
</template>
