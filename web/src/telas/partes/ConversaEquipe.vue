<!-- Conversa da equipe aberta (1 a 1 ou grupo) — o antigo abrirEquipe de telas/conversas.js.
     Vai dentro de <section class="conversa-aberta"> da tela Conversas.

         <ConversaEquipe ref="aberta" tipo="pessoa" :id="id" @abriu="..." @mudou="recarregarLista" />

     tipo: 'pessoa' | 'grupo'. @abriu: a conversa chegou (e foi marcada como lida no servidor). @mudou: enviou ou
     apagou mensagem — a lista precisa ser relida. Expõe atualizar(): relê a conversa e só redesenha se algo mudou
     (a tela chama ao receber `chat.mensagem` e na consulta lenta de segurança). -->
<script setup>
import { nextTick, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import { dataHora, NOME_PAPEL } from '@/util/formato.js';
import { vFoco } from '@/util/foco.js';
import Formulario from '@/componentes/Formulario.vue';
import FormGrupo from './FormGrupo.vue';
import { ORIGEM } from './conversas-comum.js';

const props = defineProps({
    tipo: { type: String, required: true },
    id: { type: [String, Number], required: true },
});
const emit = defineEmits(['abriu', 'mudou']);
const sessao = useSessao();

const url = `/api/chat/${props.tipo}/${props.id}`;
const grupo = props.tipo === 'grupo';
const eu = sessao.usuario.id;

const dados = ref(null);   // null = carregando
const erro = ref('');
const texto = ref('');
const caixaBolhas = ref(null);
const campo = ref(null);

/** Análise do BI compartilhada chega como texto com "#/bi/{id}": o endereço vira um link. */
const partes = t => String(t).split(/(#\/bi\/\d+)/).filter(Boolean).map(p => (/^#\/bi\/\d+$/.test(p) ? { bi: p } : { t: p }));

const assinar = d => JSON.stringify(d.mensagens.map(m => [m.id, m.lida, m.apagada])) + (d.pessoa?.online ?? '');
let assinatura = '';

/** Troca os dados na tela; rola para o fim se pedido ou se a pessoa já estava no fim. */
async function desenhar(novo, rolar) {
    const c = caixaBolhas.value;
    const noFim = !c || c.scrollHeight - c.scrollTop - c.clientHeight < 60;
    dados.value = novo;
    assinatura = assinar(novo);
    await nextTick();
    if ((rolar || noFim) && caixaBolhas.value) caixaBolhas.value.scrollTop = caixaBolhas.value.scrollHeight;
}

api.get(url).then(async d => { await desenhar(d, true); emit('abriu'); }).catch(e => { erro.value = e.message; });

async function atualizar() {
    if (!dados.value) return;
    const novo = await api.get(url);
    if (assinar(novo) !== assinatura) await desenhar(novo, false);
}
defineExpose({ atualizar });

async function apagar(m) {
    if (!await confirmar('Apagar a mensagem?', 'Ela some para todos e fica "mensagem apagada".', 'Apagar', true)) return;
    try {
        await api.del('/api/chat/mensagens/' + m.id);
        await desenhar(await api.get(url), false);
        emit('mudou');
    } catch (e) { aviso(e.message, 'erro'); }
}

async function enviar() {
    await api.post(url, { texto: texto.value });
    texto.value = '';
    await desenhar(await api.get(url), true);
    emit('mudou');
    campo.value?.focus();
}
/** Enter envia; Shift+Enter quebra a linha. */
function tecla(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.target.form.requestSubmit(); }
}
</script>

<template>
    <div v-if="!dados" class="carregando">{{ erro || 'Carregando…' }}</div>
    <template v-else>
        <header class="conversa-topo"><a class="botao secundario mini voltar-conversas" href="#/conversas">‹ Conversas</a>
            <div data-topo class="conversa-topo-info">
                <template v-if="grupo">
                    <div><strong>{{ dados.nome }}</strong> <span class="origem" :class="ORIGEM.grupo[1]">{{ ORIGEM.grupo[0] }}</span>
                        <div class="suave pequeno">{{ dados.membros.map(m => m.id === eu ? 'você' : m.nome.split(' ')[0]).join(', ') }}</div></div>
                    <button class="botao secundario mini" type="button" @click="abrirModal(FormGrupo, { g: dados })">{{ dados.podeEditar ? 'Editar grupo' : 'Membros' }}</button>
                </template>
                <div v-else><strong>{{ dados.pessoa.nome }}</strong> <span class="origem" :class="ORIGEM.pessoa[1]">{{ ORIGEM.pessoa[0] }}</span>
                    <div class="suave pequeno">{{ NOME_PAPEL[dados.pessoa.papel] }} · <span v-if="dados.pessoa.online" class="texto-online">online</span><template
                        v-else>{{ dados.pessoa.vistoEm ? 'visto ' + dataHora(dados.pessoa.vistoEm) : 'offline' }}</template></div></div>
            </div></header>
        <div ref="caixaBolhas" class="bolhas" data-bolhas>
            <div v-for="m in dados.mensagens" :key="m.id" class="bolha" :class="[m.deId === eu ? 'minha' : 'dele', { apagada: m.apagada }]">
                <div v-if="grupo && m.deId !== eu" class="bolha-autor">{{ m.deNome }}</div>
                <div class="bolha-texto"><em v-if="m.apagada">mensagem apagada</em><template v-else><template v-for="(p, i) in partes(m.texto)" :key="i"><a v-if="p.bi" class="link-bi" :href="p.bi">Abrir análise</a><template v-else>{{ p.t }}</template></template></template></div>
                <div class="bolha-meta">{{ dataHora(m.criadoEm) }}<template v-if="!grupo && m.deId === eu && !m.apagada">{{ ' ' }}<span
                    :class="{ 'status-lida': m.lida }" :title="m.lida ? 'Lida' : 'Enviada'">{{ m.lida ? '✓✓' : '✓' }}</span></template>
                    <template v-if="m.deId === eu && !m.apagada">{{ ' ' }}<button class="link apagar-msg" type="button" title="Apagar para todos" @click="apagar(m)">apagar</button></template></div>
            </div>
            <div v-if="!dados.mensagens.length" class="vazio pequeno">Nenhuma mensagem ainda. Diga oi!</div>
        </div>
        <Formulario class="compositor" :acao="enviar" v-slot="{ enviando }">
            <div class="compositor-linha">
                <textarea ref="campo" v-model="texto" v-foco name="texto" rows="2" maxlength="4000" aria-label="Mensagem"
                          :placeholder="`Escreva para ${grupo ? 'o grupo' : dados.pessoa.nome.split(' ')[0]}…`" @keydown="tecla"></textarea>
                <button class="botao" type="submit" :disabled="enviando">Enviar</button>
            </div>
        </Formulario>
    </template>
</template>
