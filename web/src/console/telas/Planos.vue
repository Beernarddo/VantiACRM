<!-- Planos e preços (#/planos): os planos vendidos (módulos, limite de usuários e preço mensal) e o preço de cada
     módulo quando vendido como extra. -->
<script setup>
import { reactive, ref } from 'vue';
import { get, put } from '../api.js';
import { estado, numero, reais, valorCampo } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { abrirModal } from '../../util/modais.js';
import Formulario from '../../componentes/Formulario.vue';
import Chips from '../partes/Chips.vue';
import FormPlano from '../partes/FormPlano.vue';

const lista = ref([]);
/** O que está digitado em cada campo de preço: chave do módulo -> texto. */
const precos = reactive({});

async function recarregar() {
    const [planos, mods] = await Promise.all([get('/planos'), get('/modulos')]);
    lista.value = planos;
    estado.modulos = mods;
    for (const x of mods) precos[x.chave] = valorCampo(x.precoMensal);
}
await recarregar();

async function formPlano(p) {
    if (await abrirModal(FormPlano, { plano: p })) await recarregar();
}

async function salvarPrecos() {
    const mudou = estado.modulos.filter(x => {
        const v = numero(precos[x.chave]);
        if (Number.isNaN(v)) throw new Error('Preço inválido em ' + x.nome + '. Ex.: 90 ou 89,90');
        return (v ?? null) !== (x.precoMensal == null ? null : Number(x.precoMensal));
    });
    for (const x of mudou) await put(`/modulos/${x.chave}/preco`, { precoMensal: numero(precos[x.chave]) });
    aviso(mudou.length ? 'Preços salvos.' : 'Nada mudou.');
    await recarregar();
}
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Planos e preços</h1>
            <p class="suave">Cada plano libera módulos, um limite de usuários e tem um preço mensal. Todo cliente tem a base: CRM, funil, pipeline,
                relacionamento, agenda, equipe, chat interno e relatórios. Mudar um plano vale na hora para todas as contas dele.</p>
        </div>
        <button class="botao" type="button" @click="formPlano(null)">Novo plano</button>
    </div>
    <div class="grade-planos">
        <section v-for="p in lista" :key="p.id" class="cartao plano-cartao" :class="{ inativo: !p.ativo }">
            <header><h2>{{ p.nome }}</h2><span v-if="!p.ativo" class="selo cinza">Inativo</span></header>
            <div class="valor-grande">
                <template v-if="p.precoMensal != null">{{ reais(p.precoMensal) }}</template><span v-else class="suave pequeno">sem preço</span><span class="pequeno suave">{{ p.precoMensal != null ? '/mês' : '' }}</span>
            </div>
            <p class="suave pequeno">{{ p.descricao || '' }}</p>
            <div class="plano-mods"><Chips :chaves="p.modulos" /></div>
            <p class="pequeno">{{ p.maxUsuarios ? 'Até ' + p.maxUsuarios + ' usuários' : 'Usuários ilimitados' }} · {{ p.contas }} conta(s)</p>
            <button class="botao secundario mini" type="button" @click="formPlano(p)">Editar</button>
        </section>
    </div>
    <section class="cartao">
        <h2>Módulos e preço como extra</h2>
        <p class="suave pequeno">Preço mensal quando o módulo é vendido avulso, além do plano. Entra no valor de tabela das contas que têm o extra.</p>
        <Formulario :acao="salvarPrecos" v-slot="{ enviando }">
            <div class="tabela-rolagem">
                <table class="tabela-dados">
                    <thead><tr><th>Módulo</th><th>O que libera</th><th>Preço como extra (R$/mês)</th></tr></thead>
                    <tbody>
                        <tr v-for="x in estado.modulos" :key="x.chave">
                            <td><strong>{{ x.nome }}</strong></td><td class="pequeno">{{ x.descricao }}</td>
                            <td><input v-model="precos[x.chave]" :name="x.chave" inputmode="decimal" placeholder="sem preço" :aria-label="'Preço de ' + x.nome" style="max-width:140px"></td>
                        </tr>
                    </tbody>
                </table>
            </div>
            <button class="botao" type="submit" :disabled="enviando">Salvar preços</button>
        </Formulario>
    </section>
</template>
