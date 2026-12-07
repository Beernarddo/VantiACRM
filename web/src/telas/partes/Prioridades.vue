<!-- Visão Geral > Prioridades do dia (#/visao-geral/prioridades): "comece por estas". As oportunidades abertas
     que mais pedem atenção hoje, pontuadas por regras (chance, valor, previsão, tarefa atrasada, sem próxima tarefa,
     esfriando, nova sem contato), com o motivo de cada uma e atalhos para agir. (de telas/prioridades.js)

     É desenhada pela tela Visão Geral, que passa as abas pelo slot (o antigo 3º argumento `abas`):
         <Prioridades :params="params"> <div class="abas-pilula" role="tablist">...</div> </Prioridades> -->
<script>
// Responsável escolhido no filtro: continua valendo quando a pessoa sai da tela e volta.
const lembrado = { resp: null };
</script>

<script setup>
import { ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import { reais, iniciais } from '../../util/formato.js';
import { formAtividade } from '../../util/formularios.js';
import FiltroResponsavel from '../../componentes/FiltroResponsavel.vue';

defineProps({ params: { type: Array, default: () => [] } });

const resp = ref(lembrado.resp);
const buscar = () => api.get('/api/oportunidades/prioridades' + (lembrado.resp ? '?responsavelId=' + lembrado.resp : ''));
const lista = ref(await buscar());
/** O filtro usado na lista que está na tela (muda o texto do estado vazio). */
const filtrado = ref(!!lembrado.resp);

async function recarregar() {
    try {
        lista.value = await buscar();
        filtrado.value = !!lembrado.resp;
    } catch (e) {
        aviso(e.message, 'erro');
    }
}

function filtrar(v) {
    lembrado.resp = v;
    recarregar();
}

const corMotivo = m => (/vencida|atrasada/i.test(m) ? 'vermelho' : /Esfriando/.test(m) ? 'frio' : '');

async function novaTarefa(o) {
    if (await formAtividade({ tipoInicial: 'TAREFA', vinculo: { oportunidadeId: o.id, rotulo: o.titulo } })) {
        aviso('Tarefa agendada.');
        recarregar();
    }
}
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Visão Geral</h1>
            <p class="suave">Comece o dia por estas: as oportunidades abertas que mais pedem atenção agora.</p>
        </div>
        <div class="barra-filtros" style="margin:0"><FiltroResponsavel v-model="resp" @update:model-value="filtrar" /></div>
    </div>
    <slot />
    <section class="cartao">
        <template v-if="lista.length">
            <ol class="prioridades">
                <li v-for="(p, i) in lista" :key="p.oportunidade.id">
                    <span class="posicao" :aria-label="'Posição ' + (i + 1)">{{ i + 1 }}</span>
                    <div class="corpo">
                        <a :href="'#/oportunidade/' + p.oportunidade.id"><strong>{{ p.oportunidade.titulo }}</strong></a>
                        <div class="suave pequeno">{{ p.oportunidade.organizacao ? p.oportunidade.organizacao.nome + ' · ' : '' }}{{ p.oportunidade.etapa.nome }}
                            · {{ reais(p.oportunidade.valor) }}</div>
                        <div class="motivos"><span v-for="(m, j) in p.motivos" :key="j" class="selo" :class="corMotivo(m)">{{ m }}</span></div>
                    </div>
                    <span class="avatar" :title="p.oportunidade.responsavel.nome">{{ iniciais(p.oportunidade.responsavel.nome) }}</span>
                    <button class="botao secundario mini" type="button" @click="novaTarefa(p.oportunidade)">+ Tarefa</button>
                </li>
            </ol>
            <p class="suave pequeno" style="margin:12px 0 0">A ordem soma pontos por: chance da etapa, valor, previsão de fechamento vencida ou próxima,
                tarefa atrasada ou sem próxima tarefa, negociação esfriando e oportunidade nova ainda sem contato.</p>
        </template>
        <div v-else class="vazio"><strong>Nada aberto</strong>Sem oportunidades abertas{{ filtrado ? ' para este responsável' : '' }}.</div>
    </section>
</template>
