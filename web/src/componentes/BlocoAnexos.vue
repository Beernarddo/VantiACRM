<!-- Bloco "Anexos" das fichas (cliente e oportunidade): enviar, baixar e apagar arquivos (o antigo blocoAnexos).
     Não tem elemento em volta: ponha dentro do cartão, como antes.

         <section class="cartao"><BlocoAnexos :alvo="{ oportunidadeId: id }" /></section>

     alvo: { organizacaoId } ou { oportunidadeId }. Carrega sozinho, sem segurar a tela (enquanto não chega, o
     cartão fica vazio; se a busca falhar, continua vazio — igual ao antigo). -->
<script setup>
import { ref } from 'vue';
import { api } from '../api.js';
import { useSessao } from '../lojas/sessao.js';
import { aviso } from '../util/aviso.js';
import { confirmar } from '../util/modais.js';
import { dataHora } from '../util/formato.js';

const props = defineProps({ alvo: { type: Object, required: true } });
const sessao = useSessao();

const MAX = 5 * 1024 * 1024;
const tamanho = n => n < 1024 ? n + ' B' : n < 1048576 ? Math.round(n / 1024) + ' KB' : (n / 1048576).toFixed(1).replace('.', ',') + ' MB';
const [param, valor] = Object.entries(props.alvo)[0];
const lista = ref(null);   // null = ainda carregando

/** Vendedor só apaga o que ele mesmo anexou. */
const pode = a => sessao.gerencia || a.usuarioId === sessao.usuario.id;

async function carregar() { lista.value = await api.get(`/api/anexos?${param}=${valor}`); }
carregar().catch(() => { });

async function escolheu(ev) {
    const f = ev.target.files[0];
    ev.target.value = '';
    if (!f) return;
    if (f.size > MAX) { aviso('Arquivo maior que 5 MB.', 'erro'); return; }
    try { await api.enviarArquivo(`/api/anexos?${param}=${valor}`, f); aviso('Arquivo anexado.'); await carregar(); }
    catch (err) { aviso(err.message, 'erro'); }
}
async function baixar(a) {
    try { await api.baixar(`/api/anexos/${a.id}/arquivo`, a.nome); } catch (err) { aviso(err.message, 'erro'); }
}
async function apagar(a) {
    if (!await confirmar('Apagar anexo', `"${a.nome}" será apagado.`, 'Apagar', true)) return;
    try { await api.del('/api/anexos/' + a.id); aviso('Anexo apagado.'); await carregar(); } catch (err) { aviso(err.message, 'erro'); }
}
</script>

<template>
    <template v-if="lista">
        <div class="cabecalho" style="margin-bottom:8px"><h3 style="margin:0">Anexos</h3>
            <label class="botao secundario mini" style="cursor:pointer">+ Arquivo
                <input type="file" hidden @change="escolheu"></label></div>
        <ul v-if="lista.length" class="anexos">
            <li v-for="a in lista" :key="a.id"><button class="link" type="button" title="Baixar" @click="baixar(a)">📎 {{ a.nome }}</button>
                <small class="suave">{{ tamanho(a.tamanho) }} · {{ a.usuarioNome }} · {{ dataHora(a.criadoEm) }}</small>
                <button v-if="pode(a)" class="link perigo" type="button" :aria-label="'Apagar ' + a.nome" @click="apagar(a)">apagar</button></li>
        </ul>
        <p v-else class="suave pequeno">Contrato, proposta assinada, fotos… até 5 MB por arquivo.</p>
    </template>
</template>
