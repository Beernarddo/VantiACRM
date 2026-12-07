<!-- Conversa de WhatsApp ou e-mail com um cliente — o antigo abrirCanal de telas/conversas.js.
     Vai dentro de <section class="conversa-aberta"> da tela Conversas.

         <ConversaCanal ref="aberta" canal="WHATSAPP" :numero="id" @abriu="..." @mudou="recarregarLista" />

     canal: 'WHATSAPP' | 'EMAIL'; numero: o telefone ou o e-mail. @abriu: a conversa chegou. @mudou: enviou ou
     vinculou — a lista precisa ser relida. Expõe atualizar(): relê a conversa e só redesenha se algo mudou (a tela
     chama ao receber `mensagem.recebida` / `mensagem.enviada` e na consulta lenta de segurança). -->
<script setup>
import { nextTick, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { abrirModal } from '@/util/modais.js';
import { dataHora } from '@/util/formato.js';
import Formulario from '@/componentes/Formulario.vue';
import FormVincular from './FormVincular.vue';
import { ORIGEM, STATUS, NOME_STATUS, fone } from './conversas-comum.js';

const props = defineProps({
    canal: { type: String, required: true },
    numero: { type: String, required: true },
});
const emit = defineEmits(['abriu', 'mudou']);

const zap = props.canal === 'WHATSAPP';
const url = `/api/mensagens/conversa?canal=${props.canal}&numero=${encodeURIComponent(props.numero)}`;

const t = ref(null);   // null = carregando
const erro = ref('');
const f = reactive({ texto: '', assunto: '', modeloMeta: '' });
const caixaBolhas = ref(null);
const campo = ref(null);

const assinar = d => d.mensagens.map(m => m.id + m.status).join();
let assinatura = '';

/** Troca a conversa na tela e rola para o fim. `limpar`: o compositor volta ao começo (o antigo refazia o formulário). */
async function desenhar(novo, limpar) {
    t.value = novo;
    assinatura = assinar(novo);
    if (limpar) {
        f.texto = '';
        f.modeloMeta = '';
        f.assunto = novo.mensagens.filter(m => m.assunto).map(m => (m.assunto.startsWith('Re:') ? m.assunto : 'Re: ' + m.assunto)).pop() || '';
    }
    await nextTick();
    if (caixaBolhas.value) caixaBolhas.value.scrollTop = caixaBolhas.value.scrollHeight;
}

api.get(url).then(async d => { await desenhar(d, true); emit('abriu'); }).catch(e => { erro.value = e.message; });

async function atualizar() {
    if (!t.value) return;
    const novo = await api.get(url);
    // Quem está digitando não perde o que escreveu: só as mensagens mudam.
    if (assinar(novo) !== assinatura) await desenhar(novo, !f.texto);
}
defineExpose({ atualizar });

async function enviar() {
    const m = await api.post('/api/mensagens', {
        canal: props.canal, para: props.numero, contatoId: t.value.contato?.id || null, texto: f.texto,
        assunto: zap ? undefined : f.assunto, modeloMeta: (zap && !t.value.podeTextoLivre && f.modeloMeta) || null,
    });
    if (m.status === 'FALHOU') aviso(m.erro || 'A mensagem não foi enviada.', 'erro');
    await desenhar(await api.get(url), true);
    emit('mudou');
    campo.value?.focus();
}
/** Enter envia; Shift+Enter quebra a linha. */
function tecla(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.target.form.requestSubmit(); }
}

async function vincular() {
    if (!await abrirModal(FormVincular, { canal: props.canal, numero: props.numero })) return;
    await desenhar(await api.get(url), true);
    emit('mudou');
}
</script>

<template>
    <div v-if="!t" class="carregando">{{ erro || 'Carregando…' }}</div>
    <template v-else>
        <header class="conversa-topo">
            <a class="botao secundario mini voltar-conversas" :href="'#/conversas' + (zap ? '' : '/email')">‹ Conversas</a>
            <div class="conversa-topo-info">
                <strong>{{ t.nome || fone(t.numero) }}</strong> <span class="origem" :class="ORIGEM[canal][1]">{{ ORIGEM[canal][0] }}</span>
                <div class="suave pequeno">{{ fone(t.numero) }}{{ t.organizacao ? ' · ' + t.organizacao : '' }}</div>
            </div>
            <a v-if="t.contato" class="botao secundario mini" :href="'#/contato/' + t.contato.id">Ver contato</a>
            <button v-else class="botao secundario mini" type="button" @click="vincular">Vincular a contato</button>
        </header>
        <div ref="caixaBolhas" class="bolhas" data-bolhas>
            <div v-for="m in t.mensagens" :key="m.id" class="bolha" :class="[m.direcao === 'ENVIADA' ? 'minha' : 'dele', { falhou: m.status === 'FALHOU' }]">
                <div v-if="m.assunto" class="bolha-assunto">{{ m.assunto }}</div>
                <div class="bolha-texto">{{ m.texto }}</div>
                <div class="bolha-meta">{{ m.direcao === 'ENVIADA' && m.usuario ? m.usuario.nome + ' · ' : '' }}{{ dataHora(m.criadoEm) }}
                    <span v-if="m.direcao === 'ENVIADA'" :class="'status-' + m.status.toLowerCase()" :title="NOME_STATUS[m.status]">{{ ' ' + STATUS[m.status] }}</span></div>
                <div v-if="m.erro" class="bolha-erro">{{ m.erro }}</div>
            </div>
        </div>
        <Formulario class="compositor" :acao="enviar" v-slot="{ enviando }">
            <template v-if="zap && !t.podeTextoLivre">
                <p class="pequeno aviso-exige">Já passaram 24 h desde a última mensagem do cliente (ou ele nunca escreveu). A Meta só deixa enviar
                    um <strong>modelo aprovado</strong>: informe o nome dele abaixo.</p>
                <div class="campo"><label for="cv-modelo">Modelo aprovado na Meta</label><input id="cv-modelo" v-model="f.modeloMeta" name="modeloMeta" placeholder="ex.: retomar_contato"></div>
            </template>
            <div v-if="!zap" class="campo"><label for="cv-assunto">Assunto</label><input id="cv-assunto" v-model="f.assunto" name="assunto" maxlength="200"></div>
            <div class="compositor-linha">
                <textarea ref="campo" v-model="f.texto" name="texto" rows="2" maxlength="4000" aria-label="Mensagem" placeholder="Escreva a mensagem" @keydown="tecla"></textarea>
                <button class="botao" type="submit" :disabled="enviando">Enviar</button>
            </div>
        </Formulario>
    </template>
</template>
