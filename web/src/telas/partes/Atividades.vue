<!-- Agenda em lista (#/agenda/hoje, /atrasadas, /proximas, /sem-prazo, /concluidas) — de telas/atividades.js.
     É desenhada pela tela Agenda quando o endereço traz uma dessas abas. -->
<script>
import { reactive } from 'vue';

// Responsável e página sobrevivem entre visitas à tela.
const estado = reactive({ resp: null, pagina: 0 });
</script>

<script setup>
import { inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { formAtividade } from '@/util/formularios.js';
import ItemAtividade from '@/componentes/ItemAtividade.vue';
import Paginacao from '@/componentes/Paginacao.vue';
import FiltroResponsavel from '@/componentes/FiltroResponsavel.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const ABAS = {
    'atrasadas': 'Atrasadas', 'hoje': 'Hoje', 'proximas': 'Próximas', 'sem-prazo': 'Sem prazo', 'concluidas': 'Concluídas',
};
const aba = ABAS[props.params[0]] ? props.params[0] : 'hoje';

const r = ref(null);
const nAtrasadas = ref(0);
let ultima = 0;

async function carregar() {
    const minha = ++ultima;
    const base = estado.resp ? `&responsavelId=${estado.resp}` : '';
    const [lista, atrasadas] = await Promise.all([
        api.get(`/api/atividades?filtro=${aba}&pagina=${estado.pagina}${base}`),
        aba === 'atrasadas' ? null : api.get(`/api/atividades?filtro=atrasadas${base}`),
    ]);
    if (minha !== ultima) return;
    r.value = lista;
    nAtrasadas.value = aba === 'atrasadas' ? lista.total : atrasadas.total;
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

await carregar();

function trocarAba(k) { estado.pagina = 0; app.ir('agenda/' + k); }
function mudouResponsavel(v) { estado.resp = v; estado.pagina = 0; recarregar(); }
async function nova() { if (await formAtividade()) recarregar(); }
</script>

<template>
    <div class="cabecalho">
        <div><h1>Agenda</h1><p class="suave">Tarefas, ligações, reuniões e o que foi registrado.</p></div>
        <div class="acoes-ficha">
            <div class="periodo" role="group" aria-label="Visão">
                <button type="button" @click="app.ir('agenda')">Calendário</button>
                <button type="button" aria-pressed="true">Lista</button>
            </div>
            <button class="botao" type="button" @click="nova">Novo compromisso</button>
        </div>
    </div>
    <div class="abas" role="tablist">
        <button v-for="(nome, k) in ABAS" :key="k" role="tab" type="button" :aria-selected="k === aba" :data-aba="k" @click="trocarAba(k)">{{ nome }}<span
            v-if="k === 'atrasadas' && nAtrasadas" class="contador alerta">{{ nAtrasadas }}</span></button>
    </div>
    <div v-if="sessao.gerencia" class="barra-filtros"><FiltroResponsavel :model-value="estado.resp" @update:model-value="mudouResponsavel" /></div>
    <div class="cartao" style="padding:4px 20px">
        <template v-if="r.itens.length">
            <ul class="atividades">
                <ItemAtividade v-for="a in r.itens" :key="a.id" :a="a" mostrar-vinculo @mudou="recarregar" />
            </ul>
            <Paginacao :p="r" @pagina="n => { estado.pagina = n; recarregar(); }" />
        </template>
        <div v-else class="vazio"><strong>{{ aba === 'atrasadas' ? 'Nada atrasado' : 'Nada por aqui' }}</strong>{{ aba === 'hoje' ? 'Nenhuma atividade com prazo para hoje.' : '' }}</div>
    </div>
</template>
