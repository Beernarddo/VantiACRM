<!-- Paginação simples "Anterior / Próxima" (o antigo paginacao). Some quando só há uma página.

         <Paginacao :p="r" @pagina="n => { f.pagina = n; carregar(); }" />

     p: a resposta paginada da API ({ pagina (começa em 0), totalPaginas }). @pagina(n): a página pedida. -->
<script setup>
defineProps({ p: { type: Object, required: true } });
defineEmits(['pagina']);
</script>

<template>
    <div v-if="p.totalPaginas > 1" class="paginacao">
        <button class="botao secundario mini" type="button" :disabled="p.pagina === 0" @click="$emit('pagina', p.pagina - 1)">Anterior</button>
        <span class="suave pequeno">Página {{ p.pagina + 1 }} de {{ p.totalPaginas }}</span>
        <button class="botao secundario mini" type="button" :disabled="p.pagina + 1 >= p.totalPaginas" @click="$emit('pagina', p.pagina + 1)">Próxima</button>
    </div>
</template>
