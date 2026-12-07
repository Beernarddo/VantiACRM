<!-- Painel da carteira (#/painel): receita mensal, testes grátis, contas que precisam de atenção e receita por plano. -->
<script setup>
import { get } from '../api.js';
import { diasAte, reais } from '../estado.js';
import LinhaConta from '../partes/LinhaConta.vue';

const p = await get('/painel');
const maior = Math.max(1, ...p.porPlano.map(x => Number(x.receita)));
const faltam = c => diasAte(c.testeAte);
const textoFaltam = n => (n < 0 ? 'acabou' : n === 0 ? 'acaba hoje' : 'faltam ' + n + ' dia(s)');
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Painel da carteira</h1>
            <p class="suave">Receita, testes grátis e as contas que precisam de você. Clique numa conta para ver uso, implantação e histórico.</p>
        </div>
        <a class="botao" href="#/contas">Ver todas as contas</a>
    </div>
    <div class="indicadores">
        <div class="cartao indicador">
            <div class="rotulo-ind">Receita mensal</div><div class="valor">{{ reais(p.receitaMensal) }}</div>
            <div class="detalhe">{{ p.pagantes }} pagante(s) · ticket médio {{ reais(p.ticketMedio) }}</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Em teste grátis</div><div class="valor">{{ p.emTeste }}</div>
            <div class="detalhe">{{ reais(p.receitaEmTeste) }}/mês se todos fecharem</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Últimos 30 dias</div><div class="valor">{{ p.novas30dias }} nova(s)</div>
            <div class="detalhe">convertidas: {{ p.convertidas30dias }} · testes que acabaram sem fechar: {{ p.testesEncerrados30dias }}</div>
        </div>
        <div class="cartao indicador">
            <div class="rotulo-ind">Usaram na semana</div><div class="valor">{{ p.usaram7dias }} de {{ p.ativas }}</div>
            <div class="detalhe">{{ p.suspensas }} suspensa(s)</div>
        </div>
    </div>
    <div v-if="p.semPreco" class="alerta-conta">💲 {{ p.semPreco }} conta(s) pagante(s) sem valor: defina o preço dos planos em
        <a href="#/planos">Planos e preços</a> ou um valor combinado na conta, para a receita ficar certa.</div>
    <div class="grade-2 secoes">
        <section class="cartao">
            <h2>Precisam de você</h2>
            <ul v-if="p.emRisco.length || p.atencao.length" class="lista-contas">
                <LinhaConta v-for="c in p.emRisco" :key="'r' + c.id" :conta="c">
                    <span class="selo vermelho">Em risco</span><div class="pequeno">{{ c.saude.motivos.join(' · ') }}</div>
                </LinhaConta>
                <LinhaConta v-for="c in p.atencao" :key="'a' + c.id" :conta="c">
                    <span class="selo ambar">Atenção</span><div class="pequeno">{{ c.saude.motivos.join(' · ') }}</div>
                </LinhaConta>
            </ul>
            <div v-else class="vazio"><strong>Tudo em ordem</strong>Nenhuma conta parada, travada ou com erro.</div>
        </section>
        <section class="cartao">
            <h2>Testes grátis</h2>
            <ul v-if="p.testesAcabando.length" class="lista-contas">
                <LinhaConta v-for="c in p.testesAcabando" :key="c.id" :conta="c">
                    <span class="selo" :class="faltam(c) <= 3 ? 'ambar' : 'azul'">{{ textoFaltam(faltam(c)) }}</span>
                    <div class="pequeno">Implantação: {{ c.saude.passosFeitos }} de {{ c.saude.passosTotal }} · {{ reais(c.valorMensal) }}/mês</div>
                </LinhaConta>
            </ul>
            <div v-else class="vazio"><strong>Nenhuma conta em teste</strong>Crie uma conta com teste grátis em "Contas dos clientes".</div>
        </section>
    </div>
    <section class="cartao">
        <h2>Receita por plano</h2>
        <div v-if="p.porPlano.length" class="barras">
            <div v-for="x in p.porPlano" :key="x.plano" class="barra-linha">
                <span>{{ x.plano }}</span>
                <div class="trilho"><div class="preenchido" :style="{ width: Math.round(Number(x.receita) * 100 / maior) + '%' }"></div></div>
                <span class="rotulo-barra">{{ reais(x.receita) }} · {{ x.contas }} conta(s)</span>
            </div>
        </div>
        <div v-else class="vazio"><strong>Nenhum cliente pagante ainda</strong></div>
    </section>
</template>
