<!-- Casca do app logado: no computador o menu é uma barra em pílula no topo (CSS); no celular, gaveta,
     título da tela no topo, Configurações e crachá do usuário no rodapé do menu. A tela entra no <slot>. -->
<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { sessao as tokens } from './api.js';
import { useSessao } from './lojas/sessao.js';
import { TELAS, pode } from './rotas.js';
import Icone from './componentes/Icone.vue';
import Sino from './componentes/Sino.vue';

const NOME_PAPEL = { ADMIN: 'Administrador', GESTOR: 'Gestor', VENDEDOR: 'Vendedor' };
const sessao = useSessao();
const app = inject('app');
const rota = useRoute();
const menuAberto = ref(false);
const lateral = ref(null);
const tela = ref(null);

const eu = computed(() => sessao.eu);
const itens = computed(() => Object.entries(TELAS).filter(([r, t]) => t.menu && pode(r, sessao)).map(([r, t]) => ({ rota: r, ...t })));
const marcado = computed(() => rota.meta?.secao || rota.meta?.rota);
const iniciais = nome => String(nome || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase();

/** Conta com mais usuários ativos do que o plano permite (o limite trava criar e reativar; ninguém é derrubado).
    A faixa só aparece na tela Equipe, onde se cria e desativa usuário. */
const acimaDoLimite = computed(() => {
    const e = eu.value?.empresa;
    return sessao.admin && marcado.value === 'equipe' && e?.maxUsuarios != null && e.usuariosAtivos > e.maxUsuarios ? { ativos: e.usuariosAtivos, max: e.maxUsuarios, plano: e.plano } : null;
});

/** Conta em teste grátis: aviso no sino de notificações (antes era uma faixa no alto de toda tela). */
const teste = computed(() => {
    const ate = eu.value?.empresa?.testeAte;
    if (!ate) return null;
    const fim = new Date(ate + 'T12:00:00');
    const dias = Math.round((fim - new Date(new Date().toDateString() + ' 12:00')) / 86400000);
    const quando = dias <= 0 ? 'termina hoje' : dias === 1 ? 'termina amanhã' : `termina em ${dias} dias (${fim.toLocaleDateString('pt-BR')})`;
    return { perto: dias <= 3, quando };
});
const avisosSino = computed(() => !teste.value ? [] : [{
    tipo: 'TESTE', chave: 'teste-gratis', destaque: teste.value.perto,
    titulo: 'Teste grátis: ' + teste.value.quando,
    detalhe: sessao.admin ? 'Para continuar usando e manter tudo o que já foi cadastrado, fale com a Vantia Tech.' : 'Período de avaliação do Vantia.',
}]);

function encerrarSuporte() {
    tokens.sair();
    window.close();              // aberta pelo Console: fecha a aba
    location.replace('/console/');
}

// Trocou de tela: fecha a gaveta, mostra o item marcado e leva o foco para o conteúdo (leitor de tela).
watch(() => rota.fullPath, async () => {
    menuAberto.value = false;
    await nextTick();
    lateral.value?.querySelector('a.ativo')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    tela.value?.focus({ preventScroll: true });
});
onMounted(() => lateral.value?.querySelector('a.ativo')?.scrollIntoView({ block: 'nearest', inline: 'nearest' }));

// Esc fecha a gaveta; util/celular.js pede o mesmo pelo evento `vantia:fechar-menu` (VantiaCelular.fecharMenu()).
const fecharMenu = () => { menuAberto.value = false; };
const teclaMenu = e => { if (e.key === 'Escape') fecharMenu(); };
onMounted(() => {
    document.addEventListener('keydown', teclaMenu);
    window.addEventListener('vantia:fechar-menu', fecharMenu);
});
onUnmounted(() => {
    document.removeEventListener('keydown', teclaMenu);
    window.removeEventListener('vantia:fechar-menu', fecharMenu);
});

</script>

<template>
    <div class="app" :class="{ 'menu-aberto': menuAberto }" @click.self="menuAberto = false">
        <aside ref="lateral" class="lateral" aria-label="Menu">
            <!-- Marca no alto; o CRM (cadastro e prospecção) é um item do menu como os outros. -->
            <div class="nome"><img src="/img/simbolo.svg" alt=""> Vantia</div>
            <nav>
                <RouterLink v-for="i in itens" :key="i.rota" :to="'/' + i.rota" :data-rota="i.rota"
                            :class="{ ativo: marcado === i.rota }" :aria-current="marcado === i.rota ? 'page' : null"
                            active-class="" exact-active-class="" @click="menuAberto = false">
                    <Icone :nome="i.icone" /><span>{{ i.menu }}</span>
                </RouterLink>
            </nav>
            <div class="nav-rodape">
                <RouterLink to="/configuracoes" data-rota="configuracoes" title="Configurações"
                            :class="{ ativo: marcado === 'configuracoes' }" active-class="" exact-active-class="" @click="menuAberto = false">
                    <Icone nome="config" /><span>Configurações</span>
                </RouterLink>
                <div class="cracha">
                    <span class="avatar grande" aria-hidden="true">{{ iniciais(eu.usuario.nome) }}</span>
                    <div class="cracha-txt">
                        <strong>{{ eu.usuario.nome }}</strong>
                        <small>{{ NOME_PAPEL[eu.usuario.papel] }} · {{ eu.empresa.nome }}</small>
                    </div>
                    <button class="link" type="button" @click="app.sair()">Sair</button>
                </div>
            </div>
        </aside>
        <div class="principal">
            <div v-if="eu.suporteVantia" class="faixa-suporte" role="status">
                <span>Suporte Vantia: você está na conta <strong>{{ eu.empresa.nome }}</strong> como {{ eu.usuario.nome }}. Tudo o que fizer fica registrado na auditoria.</span>
                <button class="botao mini" type="button" @click="encerrarSuporte">Encerrar suporte</button>
            </div>
            <div v-if="acimaDoLimite" class="faixa-teste perto" role="status" data-limite-usuarios>
                <span>O plano {{ acimaDoLimite.plano }} permite até {{ acimaDoLimite.max }} usuários ativos e a conta tem {{ acimaDoLimite.ativos }}. Ninguém perde o acesso, mas não dá para criar nem reativar usuários até desativar {{ acimaDoLimite.ativos - acimaDoLimite.max }} ou mudar de plano com a Vantia Tech.</span>
            </div>
            <header class="topo">
                <button class="abrir-menu" type="button" aria-label="Menu" :aria-expanded="menuAberto" @click="menuAberto = !menuAberto"><Icone nome="menu" /></button>
                <h1 class="topo-titulo" data-titulo>{{ rota.meta?.titulo || '' }}</h1>
                <div class="quem">
                    <Sino :extras="avisosSino" />
                    <span class="topo-nome">{{ eu.usuario.nome }}</span>
                    <span class="selo papel-selo">{{ NOME_PAPEL[eu.usuario.papel] }}</span>
                    <button class="botao secundario mini so-computador" type="button" @click="app.sair()">Sair</button>
                </div>
            </header>
            <main id="tela" ref="tela" class="conteudo" tabindex="-1"><slot /></main>
        </div>
    </div>
</template>
