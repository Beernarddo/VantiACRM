<!-- Sino de notificações do topo (o antigo notificacoes.js): atividades atrasadas e de hoje, leads novos,
     clientes fora da periodicidade, aprovações e mensagens. Usado pela Casca: <Sino /> (sem props).

     Atualiza: ao entrar; quando chega o evento de tempo real `notificacao.criada`; ao abrir o painel; ao trocar de
     tela (no máximo a cada 15 s, para o número acompanhar o que acabou de ser concluído); e a cada 2 minutos
     (atrasos dependem só do relógio, não geram evento). Se permitido, avisa pelo navegador do que é novo. -->
<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { api } from '../api.js';
import { aoEvento } from '../tempo-real.js';

const ICONE = { ATRASADA: '⏰', HOJE: '📅', LEAD_NOVO: '✨', FORA_PERIODICIDADE: '📞', APROVACAO: '✅', MENSAGEM: '💬', TESTE: '⏳' };
const CHAVE_VISTOS = 'vantia.avisados';
const AVISAVEIS = ['ATRASADA', 'HOJE', 'LEAD_NOVO', 'APROVACAO', 'MENSAGEM'];

/** extras: avisos da conta que não vêm da API (ex.: teste grátis), sempre no topo da lista.
 *  { tipo, chave, titulo, detalhe, link?, destaque? } — só os com destaque contam no número do sino. */
const props = defineProps({ extras: { type: Array, default: () => [] } });
const rota = useRoute();
const botao = ref(null);
const painel = ref(null);
const aberto = ref(false);
const r = ref(null);   // última resposta de /api/notificacoes: { total, itens: [{ tipo, titulo, detalhe, link, chave }] }
const permissao = ref('Notification' in window ? Notification.permission : 'indisponivel');

const total = computed(() => (r.value?.total ?? 0) + props.extras.filter(x => x.destaque).length);
const rotulo = computed(() => !r.value ? 'Notificações' : total.value ? `Notificações: ${total.value} pendente(s)` : 'Notificações: nada pendente');

const ler = k => { try { return JSON.parse(localStorage.getItem(k) || '[]'); } catch { return []; } };
const gravar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sem storage */ } };

async function atualizar() {
    try { r.value = await api.get('/api/notificacoes'); } catch { return; }
    avisarNavegador(r.value.itens);
}

/** Notificação do sistema só para o que ainda não foi avisado (atividades, leads novos, aprovações, mensagens). */
function avisarNavegador(itens) {
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    const vistos = new Set(ler(CHAVE_VISTOS));
    const novos = itens.filter(i => AVISAVEIS.includes(i.tipo) && !vistos.has(i.chave));
    novos.slice(0, 3).forEach(i => {
        try {
            const n = new Notification(i.titulo, { body: i.detalhe, tag: i.chave, icon: '/img/apple-touch-icon-180.png' });
            n.onclick = () => { window.focus(); location.hash = i.link; n.close(); };
        } catch { /* alguns navegadores exigem service worker */ }
    });
    novos.forEach(i => vistos.add(i.chave));
    gravar(CHAVE_VISTOS, [...vistos].slice(-300));
}

async function permitir() {
    await Notification.requestPermission();
    permissao.value = Notification.permission;
    if (r.value) avisarNavegador(r.value.itens);
}

function alternar() {
    aberto.value = !aberto.value;
    if (aberto.value) {
        permissao.value = 'Notification' in window ? Notification.permission : 'indisponivel';
        atualizar();
    }
}
function cliqueNoPainel(e) { if (e.target.closest('a')) aberto.value = false; }
function cliqueFora(e) {
    if (aberto.value && !painel.value?.contains(e.target) && !botao.value?.contains(e.target)) aberto.value = false;
}
function tecla(e) {
    if (e.key === 'Escape' && aberto.value) { aberto.value = false; botao.value?.focus(); }
}

// Trocou de tela: fecha o painel e, depois de concluir/registrar algo, o número acompanha (no máximo a cada 15 s).
let ultimaAoTrocar = 0;
watch(() => rota.fullPath, () => {
    aberto.value = false;
    if (Date.now() - ultimaAoTrocar > 15000) { ultimaAoTrocar = Date.now(); atualizar(); }
});

let relogio = null;
let pararEvento = () => { };
onMounted(() => {
    document.addEventListener('click', cliqueFora);
    document.addEventListener('keydown', tecla);
    pararEvento = aoEvento('notificacao.criada', atualizar);
    relogio = setInterval(atualizar, 120000);
    atualizar();
});
onUnmounted(() => {
    document.removeEventListener('click', cliqueFora);
    document.removeEventListener('keydown', tecla);
    pararEvento();
    clearInterval(relogio);
});
</script>

<template>
    <div class="sino-caixa">
        <button ref="botao" class="sino" type="button" aria-haspopup="true" :aria-expanded="aberto ? 'true' : 'false'" :aria-label="rotulo" data-sino @click="alternar">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>
            <span class="sino-num" :hidden="total === 0">{{ total > 99 ? '99+' : total }}</span>
        </button>
        <div ref="painel" class="sino-painel" :hidden="!aberto" data-sino-painel @click="cliqueNoPainel">
            <template v-if="aberto">
                <div class="sino-topo"><strong>Notificações</strong>
                    <button v-if="permissao === 'default'" class="botao secundario mini" type="button" @click="permitir">Avisar no navegador</button></div>
                <ul v-if="extras.length" class="sino-lista">
                    <li v-for="x in extras" :key="x.chave"><component :is="x.link ? 'a' : 'div'" :href="x.link || null" class="sino-item" :class="{ alerta: x.destaque }">
                        <span aria-hidden="true">{{ ICONE[x.tipo] || '🔔' }}</span>
                        <span><strong>{{ x.titulo }}</strong><small>{{ x.detalhe }}</small></span></component></li>
                </ul>
                <p v-if="!r" class="suave">Carregando…</p>
                <template v-else-if="r.itens.length">
                    <ul class="sino-lista">
                        <li v-for="(i, n) in r.itens" :key="i.chave || n"><a :href="i.link" class="sino-item" :class="{ alerta: i.tipo === 'ATRASADA' }">
                            <span aria-hidden="true">{{ ICONE[i.tipo] }}</span>
                            <span><strong>{{ i.titulo }}</strong><small>{{ i.detalhe }}</small></span></a></li>
                    </ul>
                    <p v-if="r.total > r.itens.length" class="suave pequeno" style="margin:8px 12px">E mais {{ r.total - r.itens.length }}. Veja na Agenda.</p>
                </template>
                <p v-else-if="!extras.length" class="suave" style="padding:12px">Tudo em dia. 🎉</p>
                <p v-else class="suave pequeno" style="padding:4px 12px 10px">Nenhuma pendência no CRM.</p>
            </template>
        </div>
    </div>
</template>
