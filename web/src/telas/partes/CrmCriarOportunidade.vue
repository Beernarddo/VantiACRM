<!-- CRM > Prospecção > Criar oportunidade: cadastro da oportunidade em página, ao lado do Criar lead
     (de telas/crm-criar-oportunidade.js). -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { camposDe } from '@/util/dados.js';
import { numOuNull } from '@/util/formato.js';
import { fixosIniciais, lerFixos } from '@/util/campos-op.js';
import { formOrganizacao } from '@/util/formularios.js';
import { useEnvio } from '@/util/envio.js';
import CampoBusca from '@/componentes/CampoBusca.vue';
import CampoResponsavel from '@/componentes/CampoResponsavel.vue';
import CamposPersonalizados from '@/componentes/CamposPersonalizados.vue';
import CamposProdutoTipo from '@/componentes/CamposProdutoTipo.vue';
import CamposValores from '@/componentes/CamposValores.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const { enviando, erro, enviar } = useEnvio();

const [etapas, produtos, defs] = await Promise.all([
    api.get('/api/funil/etapas'),
    api.get('/api/oportunidades/produtos').catch(() => []),
    camposDe('OPORTUNIDADE'),
]);

const f = reactive({ titulo: '', etapaId: etapas[0]?.id ?? '', previsaoFechamento: '', origem: '', ...fixosIniciais() });
const empresa = ref(null);
const contato = ref(null);
const responsavelId = ref(null);
const extras = ref();
/** Para onde ir depois de salvar: 'ficha' | 'outra' (o botão clicado decide). */
let depois = 'ficha';

async function cadastrarCliente() {
    const org = await formOrganizacao();
    if (org) empresa.value = { id: org.id, nome: org.nome };
}

async function salvar() {
    const op = await api.post('/api/oportunidades', {
        titulo: f.titulo, etapaId: numOuNull(f.etapaId), organizacaoId: numOuNull(empresa.value?.id), contatoId: numOuNull(contato.value?.id),
        responsavelId: numOuNull(responsavelId.value), origem: f.origem,
        previsaoFechamento: f.previsaoFechamento || null, ...lerFixos(f),
        extras: extras.value,
    });
    aviso('Oportunidade criada.');
    if (depois === 'outra') app.ir('crm/criar-oportunidade');
    else app.ir('oportunidade/' + op.id);
}
</script>

<template>
    <form class="cartao form-pagina" novalidate @submit.prevent="enviar(salvar)">
        <h1>Criar oportunidade</h1>
        <p class="suave">Negócio em andamento com um cliente. Ela entra no Pipeline, na etapa escolhida.</p>
        <div class="erro-form" role="alert">{{ erro }}</div>

        <h3 class="secao-form">Cliente</h3>
        <div class="grade-2 compacta">
            <div>
                <CampoBusca v-model="empresa" nome="organizacaoId" tipo="organizacoes" rotulo="Empresa (cliente)" />
                <p class="pequeno" style="margin-top:-8px">Não está cadastrada? <button class="link" type="button" @click="cadastrarCliente">Cadastrar cliente</button></p>
            </div>
            <CampoBusca v-model="contato" nome="contatoId" tipo="contatos" rotulo="Contato" dica="Sem empresa escolhida, usa a do contato." />
        </div>

        <h3 class="secao-form">Negócio</h3>
        <div class="campo"><label for="co-titulo">Título *</label>
            <input id="co-titulo" v-model="f.titulo" name="titulo" maxlength="160" required placeholder="Ex.: Link 500MB - Padaria Central"></div>
        <CamposProdutoTipo pre="co" :form="f" :produtos="produtos">
            <template #depois>
                <div class="campo"><label for="co-etapa">Etapa</label>
                    <select id="co-etapa" v-model="f.etapaId" name="etapaId"><option v-for="e in etapas" :key="e.id" :value="e.id">{{ e.nome }}</option></select></div>
            </template>
        </CamposProdutoTipo>
        <CamposValores pre="co" :form="f" />
        <div class="grade-3 compacta">
            <div class="campo"><label for="co-prev">Previsão de fechamento</label><input id="co-prev" v-model="f.previsaoFechamento" name="previsaoFechamento" type="date"></div>
            <div class="campo"><label for="co-origem">Origem</label><input id="co-origem" v-model="f.origem" name="origem" maxlength="60" list="co-origens">
                <datalist id="co-origens"><option>Prospecção ativa</option><option>Indicação</option><option>Site</option><option>Cliente antigo</option><option>Evento</option></datalist></div>
            <div><CampoResponsavel v-model="responsavelId" /></div>
        </div>

        <template v-if="defs.length"><h3 class="secao-form">Informações adicionais</h3><CamposPersonalizados v-model="extras" :defs="defs" /></template>

        <div class="botoes" style="justify-content:flex-start">
            <button class="botao" type="submit" :disabled="enviando" @click="depois = 'ficha'">Salvar oportunidade</button>
            <button class="botao secundario" type="submit" :disabled="enviando" @click="depois = 'outra'">Salvar e criar outra</button>
        </div>
    </form>
</template>
