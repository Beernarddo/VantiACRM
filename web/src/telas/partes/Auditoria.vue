<!-- Configurações > Auditoria (#/configuracoes/auditoria, administrador e suporte Vantia): quem fez o quê na conta (logins, senhas,
     usuários, exclusões, configurações, acesso do suporte da Vantia). (de telas/auditoria.js) -->
<script>
// Filtros aplicados: continuam valendo quando a pessoa sai da aba e volta.
const lembrado = { acao: '', de: '', ate: '', pagina: 0 };
</script>

<script setup>
import { reactive, ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import { dataHora } from '../../util/formato.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });

const ALERTAS = ['LOGIN_FALHOU', 'LOGIN_RECUSADO', 'LOGIN_2FA_FALHOU', 'EXCLUSAO', 'VANTIA_ACESSO', '2FA_DESATIVADA'];
const alerta = a => ALERTAS.includes(a);

function buscar() {
    const qs = new URLSearchParams();
    if (lembrado.acao) qs.set('acao', lembrado.acao);
    if (lembrado.de) qs.set('de', lembrado.de);
    if (lembrado.ate) qs.set('ate', lembrado.ate);
    qs.set('pagina', lembrado.pagina);
    return Promise.all([api.get('/api/auditoria/acoes'), api.get('/api/auditoria?' + qs)]);
}

const [acoesIniciais, rInicial] = await buscar();
const acoes = ref(acoesIniciais);
const r = ref(rInicial);
/** O que está nos campos do filtro (só vale depois de "Filtrar"). */
const f = reactive({ acao: lembrado.acao, de: lembrado.de, ate: lembrado.ate });
/** Havia filtro na última busca? (muda o texto do estado vazio) */
const comFiltro = ref(!!(lembrado.acao || lembrado.de || lembrado.ate));

async function recarregar() {
    const [a, novo] = await buscar();
    acoes.value = a;
    r.value = novo;
    Object.assign(f, { acao: lembrado.acao, de: lembrado.de, ate: lembrado.ate });
    comFiltro.value = !!(lembrado.acao || lembrado.de || lembrado.ate);
}

async function filtrar() {
    Object.assign(lembrado, { acao: f.acao, de: f.de, ate: f.ate, pagina: 0 });
    await recarregar();
}

async function pagina(passo) {
    lembrado.pagina += passo;
    try { await recarregar(); } catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cartao">
        <h2>Auditoria</h2>
        <p class="suave pequeno">Registro de quem fez o quê na conta: entradas, senhas erradas, usuários, exclusões, configurações e
            cada acesso do suporte da Vantia (o que o suporte faz aparece como "suporte Vantia: nome"). Ninguém consegue apagar estes registros.</p>
        <Formulario :acao="filtrar" sem-caixa class="filtros-linha" data-filtro>
            <select v-model="f.acao" name="acao" aria-label="Ação"><option value="">Todas as ações</option>
                <option v-for="(n, k) in acoes" :key="k" :value="k">{{ n }}</option></select>
            <input v-model="f.de" type="date" name="de" aria-label="De">
            <input v-model="f.ate" type="date" name="ate" aria-label="Até">
            <button class="botao secundario" type="submit">Filtrar</button>
        </Formulario>
        <template v-if="r.itens.length">
            <div class="tabela-rolagem"><table class="tabela-dados">
                <thead><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>Detalhe</th><th class="opcional">IP</th></tr></thead>
                <tbody>
                    <tr v-for="(a, i) in r.itens" :key="i">
                        <td style="white-space:nowrap">{{ dataHora(a.em) }}</td>
                        <td>{{ a.usuarioNome || '—' }}</td>
                        <td><span class="selo" :class="{ ambar: alerta(a.acao) }">{{ a.acaoNome }}</span></td>
                        <td><template v-if="a.detalhe">{{ a.detalhe }}</template><span v-else class="suave">—</span></td>
                        <td class="opcional suave">{{ a.ip || '—' }}</td>
                    </tr>
                </tbody>
            </table></div>
            <div class="botoes" style="justify-content:space-between;align-items:center">
                <span class="suave pequeno">{{ r.total }} registro(s) · página {{ r.pagina + 1 }} de {{ Math.max(1, r.totalPaginas) }}</span>
                <!-- Os dois botões na mesma linha do código: o espaço entre eles faz parte do desenho. -->
                <span><button class="botao secundario mini" type="button" :disabled="r.pagina === 0" @click="pagina(-1)">Mais recentes</button> <button class="botao secundario mini" type="button" :disabled="r.pagina + 1 >= r.totalPaginas" @click="pagina(1)">Mais antigos</button></span>
            </div>
        </template>
        <div v-else class="vazio"><strong>Nada registrado{{ comFiltro ? ' com esses filtros' : '' }}</strong>Os registros começam a partir desta versão.</div>
    </div>
</template>
