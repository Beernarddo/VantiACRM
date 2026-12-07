<!-- Relacionamento > Contatos: as pessoas dos clientes. Busca por nome, empresa, cargo, e-mail ou telefone
     (de telas/contatos.js). -->
<script>
import { reactive } from 'vue';

// Busca e página sobrevivem entre visitas à tela.
const estado = reactive({ q: '', pagina: 0 });
</script>

<script setup>
import { inject, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { formContato } from '@/util/formularios.js';
import Paginacao from '@/componentes/Paginacao.vue';
import BotoesContato from '@/componentes/BotoesContato.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

const r = ref(null);
const busca = ref(estado.q);
let relogio, ultima = 0;
onUnmounted(() => clearTimeout(relogio));

async function carregar() {
    const minha = ++ultima;
    const lista = await api.get(`/api/contatos?q=${encodeURIComponent(estado.q)}&pagina=${estado.pagina}`);
    if (minha === ultima) r.value = lista;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

await carregar();

function digitou() {
    clearTimeout(relogio);
    relogio = setTimeout(() => { estado.q = busca.value; estado.pagina = 0; recarregar(); }, 300);
}
async function novo() {
    const c = await formContato();
    if (c) app.ir('contato/' + c.id);
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <div><h1>Contatos</h1><p class="suave">{{ r.total }} pessoa(s) dos clientes</p></div>
        <div class="acoes-ficha">
            <input v-model="busca" type="search" data-busca-lista placeholder="Nome, empresa, cargo, e-mail ou telefone" aria-label="Buscar contato" style="width:300px" @input="digitou">
            <button class="botao" type="button" @click="novo">Cadastrar contato</button>
        </div>
    </div>
    <div class="cartao" style="padding:8px 12px">
        <template v-if="r.itens.length">
            <div class="tabela-rolagem alta"><table>
                <thead><tr><th>Nome</th><th>Cliente</th><th class="opcional">Cargo · Depto.</th><th class="opcional">Papéis</th><th>Falar</th></tr></thead>
                <tbody>
                    <tr v-for="c in r.itens" :key="c.id">
                        <td><a class="forte" :href="'#/contato/' + c.id">{{ c.nome }}</a></td>
                        <td><a v-if="c.organizacao" :href="'#/organizacao/' + c.organizacao.id">{{ c.organizacao.nome }}</a><span v-else class="suave">—</span></td>
                        <td class="opcional"><template v-if="c.cargo || c.departamento">{{ [c.cargo, c.departamento].filter(Boolean).join(' · ') }}</template><span v-else class="suave">—</span></td>
                        <td class="opcional"><template v-if="c.papeis.length"><template v-for="p in c.papeis" :key="p"><span class="selo">{{ p }}</span>{{ ' ' }}</template></template><span v-else class="suave">—</span></td>
                        <td><div class="acoes-contato"><BotoesContato :contato="c" /></div></td>
                    </tr>
                </tbody>
            </table></div>
            <Paginacao :p="r" @pagina="n => { estado.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>{{ estado.q ? 'Nenhum contato encontrado' : 'Nenhum contato cadastrado' }}</strong>{{ estado.q ? 'Tente outra busca.' : 'Cadastre as pessoas de cada cliente.' }}</div>
    </div>
</template>
