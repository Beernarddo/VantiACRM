<!-- Contas dos clientes (#/contas): lista com saúde, implantação, plano e valor; filtro por situação e busca;
     criar conta, editar plano e valor e "Configurar" (abre o CRM do cliente como suporte). -->
<script>
import { reactive } from 'vue';

// Fica fora do componente: o filtro escolhido continua valendo quando se volta para esta tela.
const filtro = reactive({ q: '', situacao: '' });
const SITUACOES = [['', 'Todas'], ['pagantes', 'Pagantes'], ['teste', 'Em teste'], ['risco', 'Precisam de atenção'], ['suspensas', 'Suspensas']];
</script>

<script setup>
import { ref } from 'vue';
import { get } from '../api.js';
import { configurar, dia, nomeModulo, reais } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { dataHora } from '../../util/formato.js';
import { abrirModal } from '../../util/modais.js';
import Formulario from '../../componentes/Formulario.vue';
import Progresso from '../partes/Progresso.vue';
import SeloSaude from '../partes/SeloSaude.vue';
import SeloSituacao from '../partes/SeloSituacao.vue';
import FormConta from '../partes/FormConta.vue';
import FormNovaConta from '../partes/FormNovaConta.vue';
import MostrarSenha from '../partes/MostrarSenha.vue';

function buscarContas() {
    const qs = new URLSearchParams();
    if (filtro.q) qs.set('q', filtro.q);
    if (filtro.situacao) qs.set('situacao', filtro.situacao);
    return get('/contas' + (qs.toString() ? '?' + qs : ''));
}

const [inicial, planosIniciais] = await Promise.all([buscarContas(), get('/planos')]);
const r = ref(inicial);
const planos = ref(planosIniciais);
const busca = ref(filtro.q);

async function recarregar() {
    [r.value, planos.value] = await Promise.all([buscarContas(), get('/planos')]);
}

async function buscar() {
    filtro.q = busca.value || '';
    await recarregar();
}

async function porSituacao(k) {
    filtro.situacao = k;
    await recarregar();
}

async function nova() {
    const c = await abrirModal(FormNovaConta, { planos: planos.value });
    if (!c) return;
    await recarregar();
    abrirModal(MostrarSenha, { titulo: 'Conta de ' + c.empresa + ' criada', nome: c.nome, email: c.email, senha: c.senhaProvisoria, endereco: location.origin });
}

async function editar(id) {
    let conta;
    try { conta = await get('/contas/' + id); } catch (e) { aviso(e.message, 'erro'); return; }
    if (await abrirModal(FormConta, { conta, planos: planos.value })) await recarregar();
}
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Contas dos clientes</h1>
            <p class="suave">Saúde, implantação, plano e valor de cada cliente. "Editar" muda plano, módulos, limite de usuários e valor. Clique no nome para ver tudo da conta.
                "Configurar" abre o CRM do cliente numa aba de suporte (1 hora, fica no histórico).</p>
        </div>
        <button class="botao" type="button" @click="nova">Nova conta</button>
    </div>
    <div class="cartao">
        <div class="chips" role="group" aria-label="Situação">
            <button v-for="[k, n] in SITUACOES" :key="k" class="chip" :class="{ ativo: filtro.situacao === k }" type="button"
                    :aria-pressed="filtro.situacao === k" @click="porSituacao(k)">{{ n }}</button>
        </div>
        <Formulario class="filtros-linha" role="search" sem-caixa :acao="buscar">
            <input v-model="busca" name="q" placeholder="Buscar por empresa, CNPJ ou e-mail" aria-label="Buscar">
            <button class="botao secundario" type="submit">Buscar</button>
        </Formulario>
        <div v-if="r.lista.length" class="tabela-rolagem">
            <table class="tabela-dados tabela-contas">
                <thead><tr><th>Empresa</th><th>Plano e valor</th><th>Saúde</th><th>Implantação</th><th>Situação</th><th></th></tr></thead>
                <tbody>
                    <tr v-for="c in r.lista" :key="c.id">
                        <td>
                            <a :href="'#/contas/' + c.id"><strong>{{ c.nome }}</strong></a>
                            <div class="suave pequeno">{{ c.segmentoNome || '' }} · desde {{ dia(c.criadoEm.slice(0, 10)) }}</div>
                            <div class="suave pequeno">{{ c.admin || '—' }} · {{ c.adminEmail || '' }}</div>
                        </td>
                        <td>
                            <strong>{{ c.plano || 'sem plano' }}</strong>
                            <div v-if="c.extras.length" class="pequeno">+ {{ c.extras.map(nomeModulo).join(', ') }}</div>
                            <div class="pequeno">{{ reais(c.valorMensal) }}/mês{{ c.valorCombinado != null ? ' (combinado)' : '' }}</div>
                        </td>
                        <td>
                            <SeloSaude :saude="c.saude" />
                            <div class="suave pequeno">{{ c.saude.motivos[0] || (c.ultimoAcesso ? 'último acesso ' + dataHora(c.ultimoAcesso) : '') }}</div>
                            <div class="suave pequeno">{{ c.saude.usuariosAtivos7 }} de {{ c.usuarios }} usuário(s) na semana</div>
                        </td>
                        <td><Progresso :feitos="c.saude.passosFeitos" :total="c.saude.passosTotal" /></td>
                        <td><SeloSituacao :conta="c" /><div v-if="!c.ativa" class="suave pequeno">{{ c.bloqueioMotivo || '' }}</div></td>
                        <td>
                            <div class="acoes">
                                <button class="botao mini" type="button" @click="editar(c.id)">Editar</button>
                                <button class="botao secundario mini" type="button" @click="configurar(c.id)">Configurar</button>
                                <a class="botao secundario mini" :href="'#/contas/' + c.id">Abrir</a>
                            </div>
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
        <div v-else class="vazio"><strong>Nenhuma conta encontrada</strong>{{ filtro.q || filtro.situacao ? 'Mude a busca ou o filtro.' : 'Crie a conta de um cliente.' }}</div>
    </div>
</template>
