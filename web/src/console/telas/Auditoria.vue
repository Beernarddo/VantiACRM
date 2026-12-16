<!-- Auditoria do Console (#/auditoria): o que cada operador fez (equipe, senhas, verificação em duas etapas, planos,
     preços, contas, teste grátis, suspensão e "entrar como suporte"), com quando e de qual IP. Só leitura: o
     servidor não deixa alterar nem apagar. -->
<script setup>
import { reactive, ref } from 'vue';
import { get } from '../api.js';
import { aviso } from '../../util/aviso.js';
import { dataHora } from '../../util/formato.js';
import Formulario from '../../componentes/Formulario.vue';

const ALERTAS = ['LOGIN_FALHOU', 'LOGIN_2FA_FALHOU', 'OPERADOR_2FA_ZERADA', 'OPERADOR_SENHA', 'OPERADOR_DESATIVADO', 'SUPORTE', 'CONTA_SUSPENSA'];

/** Filtros aplicados na última busca. */
const filtro = reactive({ acao: '', operadorId: '', pagina: 0 });
/** O que está nos campos (só vale depois de "Filtrar"). */
const f = reactive({ acao: '', operadorId: '' });

function buscar() {
    const qs = new URLSearchParams();
    if (filtro.acao) qs.set('acao', filtro.acao);
    if (filtro.operadorId) qs.set('operadorId', filtro.operadorId);
    qs.set('pagina', filtro.pagina);
    return get('/auditoria?' + qs);
}

const [acoes, operadores, inicial] = await Promise.all([get('/auditoria/acoes'), get('/operadores'), buscar()]);
const r = ref(inicial);

async function filtrar() {
    Object.assign(filtro, { acao: f.acao, operadorId: f.operadorId, pagina: 0 });
    r.value = await buscar();
}

async function pagina(passo) {
    filtro.pagina += passo;
    try { r.value = await buscar(); } catch (e) { filtro.pagina -= passo; aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Auditoria do Console</h1>
            <p class="suave">Quem da equipe Vantia fez o quê: equipe, senhas, planos, preços, contas e acessos de suporte. Ninguém consegue apagar estes registros.</p></div>
    </div>
    <div class="cartao">
        <Formulario :acao="filtrar" sem-caixa class="filtros-linha">
            <select v-model="f.acao" name="acao" aria-label="Ação"><option value="">Todas as ações</option>
                <option v-for="(n, k) in acoes" :key="k" :value="k">{{ n }}</option></select>
            <select v-model="f.operadorId" name="operador" aria-label="Operador"><option value="">Toda a equipe</option>
                <option v-for="o in operadores" :key="o.id" :value="o.id">{{ o.nome }}</option></select>
            <button class="botao secundario" type="submit">Filtrar</button>
        </Formulario>
        <template v-if="r.itens.length">
            <div class="tabela-rolagem"><table class="tabela-dados">
                <thead><tr><th>Quando</th><th>Quem</th><th>Ação</th><th>Alvo</th><th>Detalhe</th><th class="opcional">IP</th></tr></thead>
                <tbody>
                    <tr v-for="a in r.itens" :key="a.id">
                        <td style="white-space:nowrap">{{ dataHora(a.em) }}</td>
                        <td>{{ a.operadorNome || '—' }}</td>
                        <td><span class="selo" :class="{ ambar: ALERTAS.includes(a.acao) }">{{ a.acaoNome }}</span></td>
                        <td><template v-if="a.alvo">{{ a.alvo }}</template><span v-else class="suave">—</span></td>
                        <td><template v-if="a.detalhe">{{ a.detalhe }}</template><span v-else class="suave">—</span></td>
                        <td class="opcional suave">{{ a.ip || '—' }}</td>
                    </tr>
                </tbody>
            </table></div>
            <div class="botoes" style="justify-content:space-between;align-items:center">
                <span class="suave pequeno">{{ r.total }} registro(s) · página {{ r.pagina + 1 }} de {{ Math.max(1, r.totalPaginas) }}</span>
                <span><button class="botao secundario mini" type="button" :disabled="r.pagina === 0" @click="pagina(-1)">Mais recentes</button> <button class="botao secundario mini" type="button" :disabled="r.pagina + 1 >= r.totalPaginas" @click="pagina(1)">Mais antigos</button></span>
            </div>
        </template>
        <div v-else class="vazio"><strong>Nada registrado{{ filtro.acao || filtro.operadorId ? ' com esses filtros' : '' }}</strong>Os registros começam a partir desta versão.</div>
    </div>
</template>
