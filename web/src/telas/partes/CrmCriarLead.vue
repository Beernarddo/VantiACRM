<!-- CRM > Prospecção > Criar lead: cadastro do lead em página, com aviso de duplicidade pelo CNPJ / telefone
     antes de salvar (de telas/crm-criar-lead.js). -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { camposDe } from '@/util/dados.js';
import { cnpjFmt, numOuNull, STATUS_LEAD } from '@/util/formato.js';
import { formConverter } from '@/util/formularios.js';
import { useEnvio } from '@/util/envio.js';
import { vFoco } from '@/util/foco.js';
import Selo from '@/componentes/Selo.vue';
import CampoResponsavel from '@/componentes/CampoResponsavel.vue';
import CamposPersonalizados from '@/componentes/CamposPersonalizados.vue';
import { crmEstado } from './crm-estado.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const { enviando, erro, enviar } = useEnvio();

// O que veio da tela Buscar ("Criar lead com este CNPJ").
const pre = crmEstado.prefillLead || {};
crmEstado.prefillLead = null;

const [opcoes, defs] = await Promise.all([
    api.get('/api/leads/opcoes').catch(() => ({ interesses: [], campanhas: [] })),
    camposDe('LEAD'),
]);
const STATUS = Object.entries(STATUS_LEAD).filter(([k]) => k !== 'CONVERTIDO');

const f = reactive({
    razaoSocial: pre.razaoSocial || '', cnpj: cnpjFmt(pre.cnpj),
    contatoNome: '', telefone: pre.telefone || '', email: '',
    interesse: '', status: STATUS[0][0], origem: '', campanha: '', observacoes: '',
});
const responsavelId = ref(null);
const extras = ref();
/** Para onde ir depois de salvar: 'lista' | 'outro' | 'oportunidade' (o botão clicado decide). */
let depois = 'lista';

// Aviso de duplicidade: confere CNPJ e telefone na base inteira assim que a pessoa sai do campo.
const duplicado = ref(null);
async function conferir() {
    const cnpj = f.cnpj.replace(/\D/g, '');
    const tel = f.telefone.replace(/\D/g, '');
    const termo = cnpj.length >= 8 ? cnpj : tel.length >= 8 ? tel : '';
    if (!termo) { duplicado.value = null; return; }
    const r = await api.get('/api/crm/busca?q=' + termo).catch(() => null);
    duplicado.value = !r || (!r.clientes.length && !r.leads.length) ? null : r;
}
if (pre.cnpj || pre.telefone) conferir();

async function salvar() {
    // Para o vendedor o campo de responsável não existe (null): o servidor usa o próprio vendedor.
    // Gestão: "Sem responsável" (0) manda null de propósito e o lead fica na fila.
    const corpo = { ...f, extras: extras.value };
    const resp = numOuNull(responsavelId.value);
    if (resp === 0) corpo.responsavelId = null; else if (resp !== null) corpo.responsavelId = resp;
    const lead = await api.post('/api/leads', corpo);
    aviso('Lead criado.');
    if (depois === 'outro') { app.ir('crm/criar-lead'); return; }
    if (depois === 'oportunidade') {
        const op = await formConverter(lead);
        if (op) { app.ir('oportunidade/' + op.id); return; }
    }
    app.ir('visao-geral/leads');
}
</script>

<template>
    <form class="cartao form-pagina" novalidate @submit.prevent="enviar(salvar)">
        <h1>Criar lead</h1>
        <p class="suave">Empresa interessada que ainda não é cliente. Quando qualificar, gere a oportunidade a partir dela.</p>
        <div class="erro-form" role="alert">{{ erro }}</div>

        <h3 class="secao-form">Empresa</h3>
        <div class="grade-2 compacta">
            <div class="campo"><label for="cl-razao">Razão social *</label><input id="cl-razao" v-model="f.razaoSocial" v-foco name="razaoSocial" maxlength="160" required></div>
            <div class="campo"><label for="cl-cnpj">CNPJ</label><input id="cl-cnpj" v-model="f.cnpj" name="cnpj" maxlength="20" inputmode="numeric" @blur="conferir"></div>
        </div>
        <div data-duplicado>
            <div v-if="duplicado" class="alerta-duplicado">
                <strong>Atenção: já existe na base</strong>
                <ul>
                    <li v-for="c in duplicado.clientes" :key="'c' + c.id">Cliente <a :href="'#/organizacao/' + c.id">{{ c.nome }}</a> · {{ c.responsavel?.nome || 'sem responsável' }}</li>
                    <li v-for="l in duplicado.leads" :key="'l' + l.id">Lead <strong>{{ l.razaoSocial }}</strong> <Selo tipo="lead" :valor="l.status" /> · {{ l.responsavel?.nome || 'sem responsável' }}</li>
                </ul>
                <span class="pequeno">Confira antes de criar outro para não prospectar duas vezes a mesma empresa.</span>
            </div>
        </div>

        <h3 class="secao-form">Contato</h3>
        <div class="grade-3 compacta">
            <div class="campo"><label for="cl-contato">Nome do contato</label><input id="cl-contato" v-model="f.contatoNome" name="contatoNome" maxlength="120"></div>
            <div class="campo"><label for="cl-tel">Telefone</label><input id="cl-tel" v-model="f.telefone" name="telefone" type="tel" maxlength="30" @blur="conferir"></div>
            <div class="campo"><label for="cl-email">E-mail</label><input id="cl-email" v-model="f.email" name="email" type="email" maxlength="160"></div>
        </div>

        <h3 class="secao-form">Prospecção</h3>
        <div class="grade-3 compacta">
            <div class="campo"><label for="cl-int">Interesse</label><input id="cl-int" v-model="f.interesse" name="interesse" maxlength="120" list="cl-ints" placeholder="Produto de interesse">
                <datalist id="cl-ints"><option v-for="i in opcoes.interesses" :key="i" :value="i" /></datalist></div>
            <div class="campo"><label for="cl-status">Status</label>
                <select id="cl-status" v-model="f.status" name="status"><option v-for="[k, n] in STATUS" :key="k" :value="k">{{ n }}</option></select></div>
            <div class="campo"><label for="cl-origem">Origem</label><input id="cl-origem" v-model="f.origem" name="origem" maxlength="60" list="cl-origens">
                <datalist id="cl-origens"><option>Prospecção ativa</option><option>Indicação</option><option>Site</option><option>Redes sociais</option><option>Evento</option></datalist></div>
        </div>
        <div class="grade-2 compacta">
            <div class="campo"><label for="cl-camp">Campanha</label><input id="cl-camp" v-model="f.campanha" name="campanha" maxlength="80" list="cl-camps">
                <datalist id="cl-camps"><option v-for="c in opcoes.campanhas" :key="c" :value="c" /></datalist></div>
            <div><CampoResponsavel v-model="responsavelId" rotulo="Responsável pelo lead" fila /></div>
        </div>
        <template v-if="defs.length"><h3 class="secao-form">Informações adicionais</h3><CamposPersonalizados v-model="extras" :defs="defs" /></template>
        <div class="campo"><label for="cl-obs">Observações</label><textarea id="cl-obs" v-model="f.observacoes" name="observacoes" maxlength="2000" rows="3"></textarea></div>

        <div class="botoes" style="justify-content:flex-start">
            <button class="botao" type="submit" :disabled="enviando" @click="depois = 'lista'">Salvar lead</button>
            <button class="botao secundario" type="submit" :disabled="enviando" @click="depois = 'outro'">Salvar e criar outro</button>
            <button class="botao secundario" type="submit" :disabled="enviando" @click="depois = 'oportunidade'">Salvar e gerar oportunidade</button>
        </div>
    </form>
</template>
