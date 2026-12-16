<!-- Conversas (como a Comunicação do Nexo): uma lista só com a equipe (1 a 1 e grupos) e o WhatsApp dos clientes,
     cada conversa com o selo de onde vem (Equipe, Grupo, WhatsApp). E-mail fica na aba separada. (de telas/conversas.js)
     Rotas: #/conversas, #/conversas/pessoa/{id}, #/conversas/grupo/{id}, #/conversas/WHATSAPP/{numero},
            #/conversas/email[/{e-mail}] (o antigo #/conversas/EMAIL/{e-mail} também abre a aba de e-mail).

     Tempo real: em vez de consultar a cada 5 s, ouve `mensagem.recebida` / `mensagem.enviada` (WhatsApp e e-mail) e
     `chat.mensagem` (equipe) e relê a lista e a conversa aberta. Fica uma consulta lenta de segurança (60 s) para o
     caso de a conexão cair. No celular, a conversa aberta ocupa a tela toda (classe `com-aberta`, estilos/celular.css). -->
<script>
// Sobrevive entre visitas (no antigo, `const st` no topo do módulo).
const st = { filtro: 'tudo', busca: '' };
</script>

<script setup>
import { computed, inject, onMounted, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { aoEvento } from '@/tempo-real.js';
import { useSessao } from '@/lojas/sessao.js';
import { abrirModal } from '@/util/modais.js';
import { iniciais, NOME_PAPEL } from '@/util/formato.js';
import ConversaEquipe from './partes/ConversaEquipe.vue';
import ConversaCanal from './partes/ConversaCanal.vue';
import FormGrupo from './partes/FormGrupo.vue';
import FormNovaMensagem from './partes/FormNovaMensagem.vue';
import { ORIGEM, fone, quandoCurto } from './partes/conversas-comum.js';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const FILTROS = [['tudo', 'Tudo'], ['equipe', 'Equipe'], ['zap', 'WhatsApp']];

// O roteador já entrega os pedaços do endereço decodificados (o antigo decodificava aqui).
const tipo = props.params[0] === 'EMAIL' ? 'email' : props.params[0] || null;
const id = props.params[1] || null;
const aba = tipo === 'email' ? 'email' : 'chat';
const comAberta = !!(id || (tipo && tipo !== 'email'));
/** A conversa aberta: tipo 'pessoa' | 'grupo' | 'WHATSAPP' | 'EMAIL' (ou null) e o id dela. */
const atual = { tipo: aba === 'email' ? (id ? 'EMAIL' : null) : tipo, id };
const daEquipe = atual.tipo === 'pessoa' || atual.tipo === 'grupo';
const doCanal = atual.tipo === 'WHATSAPP' || atual.tipo === 'EMAIL';

const filtro = ref(st.filtro);
const busca = ref(st.busca);
const itens = ref(null);     // null = carregando
const aberta = ref(null);    // o componente da conversa aberta (tem atualizar())

// ---------- tempo real ----------
let parar = [];
let relogio = null;
const atualizarAberta = () => aberta.value?.atualizar().catch(() => null);
onMounted(() => {
    parar = [
        aoEvento('mensagem.recebida', () => aoChegar(doCanal)),
        aoEvento('mensagem.enviada', () => aoChegar(doCanal)),
        aoEvento('chat.mensagem', () => { if (aba === 'chat') aoChegar(daEquipe); }),
    ];
    // Consulta lenta de segurança (mensagens novas, quem está online) para o caso de a conexão cair.
    relogio = setInterval(() => { if (!document.hidden) aoChegar(true); }, 60000);
});
onUnmounted(() => {
    parar.forEach(p => p());
    clearInterval(relogio);
});
async function aoChegar(comAbertaTambem) {
    // A conversa aberta primeiro: ao relê-la o servidor a marca como lida, e a lista já vem sem o contador.
    if (comAbertaTambem) await atualizarAberta();
    await carregarLista().catch(() => null);
}

const estado = await api.get('/api/mensagens/estado');

// ---------- lista ----------
/** Equipe (pessoas e grupos) + WhatsApp, numa lista só ordenada pela última mensagem. */
async function itensChat() {
    const [chat, zap] = await Promise.all([
        sessao.temModulo('chat') ? api.get('/api/chat') : { grupos: [], pessoas: [] },
        sessao.temModulo('whatsapp') ? api.get('/api/mensagens/conversas').catch(() => []) : [],
    ]);
    const lista = [
        ...chat.grupos.map(g => ({ tipo: 'grupo', id: g.id, nome: g.nome, sub: g.membros + ' pessoas',
            previa: g.ultima ? (g.ultima.minha ? 'Você: ' : (g.ultima.deNome || '').split(' ')[0] + ': ') + g.ultima.texto : null,
            quando: g.ultima?.quando, naoLidas: g.naoLidas })),
        ...chat.pessoas.map(p => ({ tipo: 'pessoa', id: p.pessoa.id, nome: p.pessoa.nome, sub: NOME_PAPEL[p.pessoa.papel],
            previa: p.ultima ? (p.ultima.minha ? (p.ultima.lida ? '✓✓ ' : '✓ ') + 'Você: ' : '') + p.ultima.texto : null,
            quando: p.ultima?.quando, naoLidas: p.naoLidas, online: p.pessoa.online })),
        ...zap.filter(c => c.canal === 'WHATSAPP').map(c => ({ tipo: 'WHATSAPP', id: c.numero, nome: c.nome || fone(c.numero),
            sub: c.nome ? fone(c.numero) : 'cliente', previa: (c.ultimaDirecao === 'ENVIADA' ? 'Você: ' : '') + c.ultimoTexto,
            quando: c.quando, naoLidas: c.naoLidas })),
    ];
    return lista.sort((a, b) => (b.quando ? 1 : 0) - (a.quando ? 1 : 0) || String(b.quando || '').localeCompare(String(a.quando || ''))
        || a.nome.localeCompare(b.nome, 'pt-BR'));
}
async function itensEmail() {
    const lista = await api.get('/api/mensagens/conversas').catch(() => []);
    return lista.filter(c => c.canal === 'EMAIL').map(c => ({ tipo: 'EMAIL', id: c.numero, nome: c.nome || c.numero,
        sub: c.nome ? c.numero : null, previa: (c.ultimaDirecao === 'ENVIADA' ? 'Você: ' : '') + c.ultimoTexto, quando: c.quando, naoLidas: c.naoLidas }));
}

const ativa = i => i.tipo === atual.tipo && String(i.id) === String(atual.id);
let pedido = 0;
async function carregarLista() {
    const meu = ++pedido;
    const lista = aba === 'chat' ? await itensChat() : await itensEmail();
    if (meu !== pedido) return;   // já saiu uma busca mais nova
    itens.value = lista;
    if (meu > pedidoAoAbrir) lidaAgora.value = false;   // lista buscada depois de abrir: o contador do servidor já vale
}
const erroLista = ref('');
/** A conversa aberta acabou de ser lida: o contador dela some da lista (que pode ter sido buscada antes). */
const lidaAgora = ref(false);
let pedidoAoAbrir = Infinity;
carregarLista().catch(e => { erroLista.value = e.message; });

const visiveis = computed(() => (itens.value || []).filter(i => (aba === 'email' || filtro.value === 'tudo'
    || (filtro.value === 'equipe' && (i.tipo === 'pessoa' || i.tipo === 'grupo')) || (filtro.value === 'zap' && i.tipo === 'WHATSAPP'))
    && (!busca.value || (i.nome + ' ' + (i.sub || '')).toLowerCase().includes(busca.value.toLowerCase()))));
const textoVazio = computed(() => (busca.value || filtro.value !== 'tudo' ? 'Nada com esse filtro.'
    : aba === 'email' ? 'Nenhum e-mail enviado ainda.' : 'Ninguém por aqui ainda.'));

function conversaAbriu() { pedidoAoAbrir = pedido; lidaAgora.value = true; }
/** Enviou, apagou ou vinculou na conversa aberta: relê a lista (o servidor já conta a conversa como lida). */
function listaMudou() { carregarLista().catch(() => null); }
const naoLidas = i => (ativa(i) && lidaAgora.value ? 0 : i.naoLidas);

function escolherFiltro(k) { st.filtro = filtro.value = k; }
function digitouBusca() { st.busca = busca.value; }
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <div><h1>Conversas</h1>
            <p class="suave">{{ aba === 'chat' ? 'Equipe e WhatsApp dos clientes no mesmo lugar. O selo mostra de onde vem cada conversa.'
                : 'E-mails enviados para clientes pelo Vantia. A resposta do cliente chega na caixa de e-mail de quem enviou.' }}</p></div>
    </div>
    <div class="abas-pilula" role="tablist" style="margin-bottom:14px">
        <button role="tab" type="button" :aria-selected="aba === 'chat'" data-aba="" @click="app.ir('conversas')">Chat</button>
        <button role="tab" type="button" :aria-selected="aba === 'email'" data-aba="email" @click="app.ir('conversas/email')">E-mail</button>
    </div>
    <div class="conversas" :class="{ 'com-aberta': comAberta }">
        <aside class="conversas-lista" aria-label="Conversas">
            <div v-if="aba === 'chat'" class="conversas-ferramentas">
                <input v-model="busca" type="search" data-busca placeholder="Buscar pessoa, grupo ou cliente…" aria-label="Buscar conversa" @input="digitouBusca">
                <div class="chips" role="group" aria-label="Mostrar">
                    <button v-for="[k, n] in FILTROS" :key="k" type="button" class="chip" :class="{ ativo: filtro === k }"
                            :aria-pressed="filtro === k" :data-filtro="k" @click="escolherFiltro(k)">{{ n }}</button>
                </div>
                <div class="conversas-botoes">
                    <button class="botao secundario mini" type="button" @click="abrirModal(FormGrupo, { g: null })">+ Grupo</button>
                    <button v-if="estado.whatsapp" class="botao secundario mini" type="button" @click="abrirModal(FormNovaMensagem, { canal: 'WHATSAPP' })">+ WhatsApp</button>
                </div>
                <div v-if="!estado.whatsapp" class="conectar-zap pequeno">
                    <strong>WhatsApp não conectado.</strong>{{ ' ' }}<template v-if="sessao.admin"><a href="#/configuracoes/canais">Conectar o WhatsApp da empresa</a> para as conversas dos clientes aparecerem aqui.</template><template
                        v-else>Peça ao administrador para conectar o WhatsApp da empresa.</template></div>
            </div>
            <div v-else class="conversas-ferramentas">
                <button v-if="estado.email" class="botao secundario mini" type="button" @click="abrirModal(FormNovaMensagem, { canal: 'EMAIL' })">+ E-mail</button>
                <div v-else class="conectar-zap pequeno"><strong>E-mail não ligado.</strong>{{ ' ' }}<template v-if="sessao.admin"><a href="#/configuracoes/canais">Ligar o envio de e-mail</a>.</template><template
                    v-else>Peça ao administrador para ligar o envio de e-mail.</template></div>
            </div>
            <div class="conversas-itens" data-itens>
                <div v-if="!itens" class="carregando pequeno">{{ erroLista || 'Carregando…' }}</div>
                <template v-else-if="visiveis.length">
                    <a v-for="i in visiveis" :key="i.tipo + ':' + i.id" class="conversa-item" :class="{ ativa: ativa(i) }"
                       :href="`#/conversas/${aba === 'email' ? 'email' : i.tipo}/${encodeURIComponent(i.id)}`">
                        <span class="av" :class="ORIGEM[i.tipo][1]" aria-hidden="true">{{ i.tipo === 'grupo' ? '#' : i.tipo === 'EMAIL' ? '@' : iniciais(i.nome) }}
                            <span v-if="i.online" class="online" title="Online agora"></span></span>
                        <span class="conversa-txt">
                            <span class="conversa-nome"><strong>{{ i.nome }}</strong></span>
                            <span class="suave pequeno"><template v-if="i.previa != null">{{ i.previa }}</template><em v-else>{{ i.sub || 'sem mensagens ainda' }}</em></span>
                            <span class="conversa-origem"><span class="origem" :class="ORIGEM[i.tipo][1]">{{ ORIGEM[i.tipo][0] }}</span><template
                                v-if="i.sub && i.previa != null">{{ ' ' }}<span class="suave pequeno">{{ i.sub }}</span></template></span>
                        </span>
                        <span class="conversa-meta"><span class="suave pequeno">{{ quandoCurto(i.quando) }}</span>
                            <span v-if="naoLidas(i)" class="sino-num">{{ naoLidas(i) }}</span></span>
                    </a>
                </template>
                <div v-else class="vazio pequeno">{{ textoVazio }}</div>
            </div>
        </aside>
        <section class="conversa-aberta" data-aberta>
            <ConversaEquipe v-if="daEquipe" ref="aberta" :tipo="atual.tipo" :id="atual.id" @abriu="conversaAbriu" @mudou="listaMudou" />
            <ConversaCanal v-else-if="doCanal" ref="aberta" :canal="atual.tipo" :numero="atual.id" @abriu="conversaAbriu" @mudou="listaMudou" />
            <div v-else-if="comAberta" class="carregando">Carregando…</div>
            <div v-else class="vazio">Escolha uma conversa.</div>
        </section>
    </div>
</template>
