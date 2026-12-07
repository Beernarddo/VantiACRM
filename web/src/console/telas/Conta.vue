<!-- Ficha de uma conta (#/contas/12): uso, implantação, plano e integrações, histórico do que a Vantia fez, e as
     ações: configurar (suporte), editar plano e valor, teste grátis (estender, reabrir, converter) e suspender. -->
<script setup>
import { computed, ref } from 'vue';
import { get, put } from '../api.js';
import { configurar, dia, diasAte, estado, MOTIVO_TESTE, nomeModulo, reais } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { dataHora } from '../../util/formato.js';
import { abrirModal, confirmar } from '../../util/modais.js';
import Chips from '../partes/Chips.vue';
import Progresso from '../partes/Progresso.vue';
import SeloSaude from '../partes/SeloSaude.vue';
import SeloSituacao from '../partes/SeloSituacao.vue';
import FormConta from '../partes/FormConta.vue';
import FormConverter from '../partes/FormConverter.vue';
import FormSuspender from '../partes/FormSuspender.vue';
import FormTeste from '../partes/FormTeste.vue';

const props = defineProps({ id: { type: Number, required: true } });

const buscar = () => Promise.all([get('/contas/' + props.id), get(`/contas/${props.id}/historico`), get('/planos')]);
const [contaInicial, histInicial, planosIniciais] = await buscar();
const c = ref(contaInicial);
const hist = ref(histInicial);
const planos = ref(planosIniciais);
estado.titulo = c.value.nome;   // a barra do topo mostra o nome da conta

async function recarregar() {
    [c.value, hist.value, planos.value] = await buscar();
    estado.titulo = c.value.nome;
}

const s = computed(() => c.value.saude);
const paradaPeloTeste = computed(() => !c.value.ativa && c.value.bloqueioMotivo === MOTIVO_TESTE);
const testeAberto = computed(() => c.value.testeAte || paradaPeloTeste.value);

async function editar() {
    if (await abrirModal(FormConta, { conta: c.value, planos: planos.value })) await recarregar();
}
async function estender() {
    if (await abrirModal(FormTeste, { conta: c.value, reabrir: paradaPeloTeste.value })) await recarregar();
}
async function converter() {
    if (await abrirModal(FormConverter, { conta: c.value })) await recarregar();
}
async function suspender() {
    if (!c.value.ativa) {
        if (!await confirmar('Reativar ' + c.value.nome + '?', 'A equipe do cliente volta a entrar normalmente.', 'Reativar')) return;
        await put(`/contas/${c.value.id}/suspensao`, { suspender: false });
        aviso('Conta reativada.');
        await recarregar();
        return;
    }
    if (await abrirModal(FormSuspender, { conta: c.value })) await recarregar();
}
</script>

<template>
    <a class="voltar" href="#/contas">← Contas dos clientes</a>
    <div class="cabecalho">
        <div>
            <div class="titulo-ficha"><h1>{{ c.nome }}</h1><SeloSituacao :conta="c" />{{ ' ' }}<SeloSaude :saude="s" /></div>
            <p class="suave">{{ c.segmentoNome || '' }}{{ c.documento ? ' · CNPJ ' + c.documento : '' }} · cliente desde {{ dia(c.criadoEm.slice(0, 10)) }}
                · administrador: {{ c.admin || '—' }} ({{ c.adminEmail || '' }})</p>
        </div>
        <div class="acoes-ficha">
            <button class="botao" type="button" @click="configurar(c.id)">Configurar</button>
            <button class="botao secundario" type="button" @click="editar">Editar plano e valor</button>
            <template v-if="testeAberto">
                <button class="botao secundario" type="button" @click="converter">Virou cliente</button>
                <button class="botao secundario" type="button" @click="estender">{{ paradaPeloTeste ? 'Reabrir teste' : 'Estender teste' }}</button>
            </template>
            <button class="botao secundario" type="button" @click="suspender">{{ c.ativa ? 'Suspender' : 'Reativar' }}</button>
        </div>
    </div>
    <div v-if="s.motivos.length" class="alerta-conta" :class="{ risco: s.nivel === 'RISCO' }">
        <strong>{{ s.nivel === 'RISCO' ? 'Em risco' : 'Atenção' }}:</strong> {{ s.motivos.join(' · ') }}</div>
    <div class="indicadores">
        <div class="cartao indicador">
            <div class="rotulo-ind">Valor mensal</div><div class="valor">{{ reais(c.valorMensal) }}</div>
            <div class="detalhe">{{ c.valorCombinado != null ? 'combinado (tabela ' + reais(c.valorTabela) + ')' : 'preço de tabela' }}</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Entraram na semana</div><div class="valor">{{ s.usuariosAtivos7 }} de {{ c.usuarios }}</div>
            <div class="detalhe">{{ s.usuariosAtivos30 }} no mês{{ c.limiteUsuarios ? ' · limite ' + c.limiteUsuarios : '' }}</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Oportunidades em 30 dias</div><div class="valor">{{ s.oportunidades30 }}</div>
            <div class="detalhe">{{ c.oportunidades }} no total</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Último acesso</div><div class="valor pequeno-valor">{{ c.ultimoAcesso ? dataHora(c.ultimoAcesso) : 'nunca' }}</div>
            <div class="detalhe">{{ s.mensagens30 }} mensagem(ns) em 30 dias</div>
        </div>
    </div>
    <div class="grade-2 secoes">
        <section class="cartao">
            <h2>Implantação</h2>
            <Progresso :feitos="s.passosFeitos" :total="s.passosTotal" />
            <ul class="lista-passos">
                <li v-for="p in s.passos" :key="p.chave" :class="{ feito: p.feito }"><span aria-hidden="true">{{ p.feito ? '✓' : '○' }}</span> {{ p.nome }}
                    <span class="sr">{{ p.feito ? '(feito)' : '(falta)' }}</span></li>
            </ul>
            <p v-if="s.passosFeitos < s.passosTotal" class="pequeno suave">Use "Configurar" para ajudar o cliente nos passos que faltam.</p>
        </section>
        <section class="cartao">
            <h2>Plano e integrações</h2>
            <dl class="dados">
                <div><dt>Plano</dt><dd><strong>{{ c.plano || 'sem plano' }}</strong>{{ c.extras.length ? ' + ' + c.extras.map(nomeModulo).join(', ') : '' }}</dd></div>
                <div><dt>Módulos liberados</dt><dd><Chips :chaves="c.modulos" /></dd></div>
                <div v-if="c.testeAte"><dt>Teste grátis</dt><dd>até {{ dia(c.testeAte) }} ({{ diasAte(c.testeAte) < 0 ? 'acabou' : 'faltam ' + diasAte(c.testeAte) + ' dia(s)' }})</dd></div>
                <div v-else-if="c.pagoDesde"><dt>Pagante desde</dt><dd>{{ dia(c.pagoDesde) }}</dd></div>
                <div v-if="s.whatsappConectado != null">
                    <dt>WhatsApp</dt>
                    <dd>
                        <span v-if="s.whatsappConectado" class="selo verde">Conectado</span><span v-else class="selo cinza">Não conectado</span>
                        <template v-if="s.whatsappFalhas7">{{ ' ' }}<span class="selo vermelho">{{ s.whatsappFalhas7 }} falha(s) na semana</span></template>
                    </dd>
                </div>
                <div v-if="c.modulos.includes('lojas')">
                    <dt>Lojas virtuais</dt>
                    <dd>{{ s.lojas }} conectada(s)<template v-if="s.lojasErros7">{{ ' ' }}<span class="selo vermelho">{{ s.lojasErros7 }} erro(s) na semana</span></template></dd>
                </div>
                <div v-if="c.observacao"><dt>Anotação interna</dt><dd>📝 {{ c.observacao }}</dd></div>
            </dl>
        </section>
    </div>
    <section class="cartao">
        <h2>Histórico da conta</h2>
        <ul v-if="hist.length" class="historico">
            <li v-for="(h, i) in hist" :key="i"><strong>{{ h.acaoNome }}</strong>{{ h.detalhe ? ': ' + h.detalhe : '' }}
                <div class="meta">{{ dataHora(h.em) }} · {{ h.quem || '' }}</div></li>
        </ul>
        <div v-else class="vazio"><strong>Nada registrado ainda</strong></div>
    </section>
</template>
