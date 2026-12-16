<!-- Configurações (rodapé do menu): agrupadas por assunto. Cada grupo tem suas sub-abas.
     Endereços continuam os mesmos de antes: #/configuracoes/{aba}. (de telas/configuracoes.js)
     Cada aba é uma sub-tela (telas/partes/*.vue; Motivos de perda está em telas/config/). -->
<script>
// Altura do conteúdo na hora de trocar de aba: a tela nova nasce com ela para a página não encolher
// (e a rolagem não pular para o topo) enquanto a aba carrega.
let alturaAnterior = 0;
</script>

<script setup>
import { defineAsyncComponent, inject, onMounted, ref } from 'vue';
import { useSessao } from '../lojas/sessao.js';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const admin = sessao.admin;
const gestao = admin || sessao.papel === 'GESTOR';
// Sessão de suporte (aberta pelo Console Vantia): mostra também o que só a Vantia configura.
const vantia = !!sessao.eu.suporteVantia;
const leads = sessao.moduloLigado('leads');
const parte = carregar => defineAsyncComponent(carregar);

// [chave, nome, sub-tela, quem vê]
const GRUPOS = [
    ['Empresa', [
        ['conta', 'Conta e funil', parte(() => import('./partes/Empresa.vue')), admin],
        // O administrador vê quem fez o quê na conta, inclusive os acessos do suporte da Vantia.
        ['auditoria', 'Auditoria', parte(() => import('./partes/Auditoria.vue')), admin || vantia],
    ]],
    ['Funil e vendas', [
        ['playbook', 'Playbook do funil', parte(() => import('./partes/FunilRegras.vue')), gestao],
        ['perda', 'Motivos de perda', parte(() => import('./config/MotivosPerda.vue')), gestao],
        ['automacoes', 'Automações', parte(() => import('./partes/Automacoes.vue')), gestao && sessao.temModulo('automacoes')],
    ]],
    ['Leads', [
        ['distribuicao', 'Distribuição', parte(() => import('./partes/Distribuicao.vue')), gestao && leads],
        ['pontuacao', 'Pontuação', parte(() => import('./partes/Pontuacao.vue')), gestao && leads],
    ]],
    ['Comunicação', [
        ['canais', 'WhatsApp e e-mail', parte(() => import('./partes/Canais.vue')), admin && sessao.temModulo('whatsapp')],
        ['modelos', 'Modelos de mensagem', parte(() => import('./partes/Modelos.vue')), gestao],
    ]],
    ['Integrações', [
        ['integracoes', 'API e webhooks', parte(() => import('./partes/Integracoes.vue')), (admin || vantia) && sessao.temModulo('integracoes')],
    ]],
    ['Meu perfil', [
        ['perfil', 'Meu perfil', parte(() => import('./partes/Conta.vue')), true],
    ]],
    ['Vantia (suporte)', [
        ['personalizacao', 'Personalização', parte(() => import('./partes/Personalizacao.vue')), vantia],
        ['campos', 'Campos personalizados', parte(() => import('./partes/Campos.vue')), vantia],
        ['lojas', 'Lojas virtuais', parte(() => import('./partes/Lojas.vue')), vantia && sessao.temModulo('lojas')],
    ]],
].map(([nome, abas]) => ({ nome, abas: abas.filter(a => a[3]).map(a => ({ chave: a[0], nome: a[1], tela: a[2] })) }))
    .filter(g => g.abas.length);

const todas = GRUPOS.flatMap(g => g.abas.map(a => ({ ...a, grupo: g })));
// Aba do endereço; se não existe (ou a pessoa não pode ver), abre a primeira.
const aba = todas.find(a => a.chave === props.params[0]) || todas[0];
const descricao = vantia ? 'Sessão de suporte: o grupo "Vantia (suporte)" só aparece para a equipe Vantia.'
    : admin ? 'Conta da empresa, funil, comunicação e o seu perfil.' : 'Seu nome, senha e avisos.';

const barraGrupos = ref(null);
const conteudo = ref(null);
const alturaMinima = ref(alturaAnterior ? alturaAnterior + 'px' : '');
alturaAnterior = 0;

function abrir(chave) {
    alturaAnterior = conteudo.value?.offsetHeight || 0;
    app.ir('configuracoes/' + chave);
}

// Só a barra rola (na horizontal) para mostrar o grupo escolhido; a página fica onde está.
onMounted(() => {
    const barra = barraGrupos.value;
    const b = barra?.querySelector('[aria-selected="true"]');
    if (b && (b.offsetLeft < barra.scrollLeft || b.offsetLeft + b.offsetWidth > barra.scrollLeft + barra.clientWidth)) {
        barra.scrollLeft = b.offsetLeft - (barra.clientWidth - b.offsetWidth) / 2;
    }
});
</script>

<template>
    <div class="cabecalho"><div><h1>Configurações</h1>
        <p class="suave">{{ descricao }}</p></div></div>
    <div v-if="GRUPOS.length > 1" ref="barraGrupos" class="abas" role="tablist" data-grupos>
        <button v-for="g in GRUPOS" :key="g.nome" role="tab" type="button" :data-grupo="g.nome"
                :aria-selected="g === aba.grupo" @click="abrir(g.abas[0].chave)">{{ g.nome }}</button>
    </div>
    <div class="abas-pilula sub-abas" role="tablist" data-sub :hidden="aba.grupo.abas.length < 2">
        <button v-for="a in aba.grupo.abas" :key="a.chave" role="tab" type="button" :data-aba="a.chave"
                :aria-selected="a.chave === aba.chave" @click="abrir(a.chave)">{{ a.nome }}</button>
    </div>
    <div ref="conteudo" data-aba-conteudo :style="{ minHeight: alturaMinima }">
        <Suspense timeout="0" @resolve="alturaMinima = ''">
            <component :is="aba.tela" :params="params.slice(1)" />
            <template #fallback><div class="carregando">Carregando…</div></template>
        </Suspense>
    </div>
</template>
