<!-- Novo/editar lead (o antigo formLead). Abra com `formLead(lead?)` de util/formularios.js.
     Devolve: o lead salvo; { convertido: oportunidade } se gerou a oportunidade; { excluido: true } se excluiu;
     ou null se cancelou. Lead existente ganha "Gerar oportunidade" e "Excluir". -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../api.js';
import { useSessao } from '../lojas/sessao.js';
import { aviso } from '../util/aviso.js';
import { abrirModal, confirmar, useModal } from '../util/modais.js';
import { camposDe } from '../util/dados.js';
import { STATUS_LEAD, cnpjFmt, numOuNull } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CampoResponsavel from './CampoResponsavel.vue';
import CamposPersonalizados from './CamposPersonalizados.vue';
import FormConverter from './FormConverter.vue';

const props = defineProps({ lead: { type: Object, default: null } });
const { fechar } = useModal();
const sessao = useSessao();
const { lead } = props;

// Lead novo criado pela gestão pode ir para o rodízio, se houver regra ativa.
const rodizio = !lead && sessao.gerencia
    && (await api.get('/api/distribuicao').catch(() => [])).some(r => r.ativo);
const [opcoes, defs] = await Promise.all([
    api.get('/api/leads/opcoes').catch(() => ({ interesses: [], campanhas: [] })),
    camposDe('LEAD'),
]);
const convertido = lead?.status === 'CONVERTIDO';
const statusPossiveis = Object.entries(STATUS_LEAD).filter(([k]) => k !== 'CONVERTIDO' || convertido);

const f = reactive({
    razaoSocial: lead?.razaoSocial || '',
    cnpj: cnpjFmt(lead?.cnpj),
    interesse: lead?.interesse || '',
    contatoNome: lead?.contatoNome || '',
    telefone: lead?.telefone || '',
    email: lead?.email || '',
    status: lead?.status || 'NOVO',
    campanha: lead?.campanha || '',
    origem: lead?.origem || '',
    codigoExterno: lead?.codigoExterno || '',
    observacoes: lead?.observacoes || '',
});
// 0 = "Sem responsável" (lead na fila); null = sem escolha (rodízio, ou o próprio vendedor).
const responsavelId = ref(lead ? (lead.responsavel?.id ?? 0) : null);
const extras = ref();
// "Gerar oportunidade" e "Excluir" trocam este modal por outro; ele some e espera a resposta.
const escondido = ref(false);

async function salvar() {
    const corpo = { ...f, extras: extras.value };
    // "Sem responsável" manda null DE PROPÓSITO (fila); sem escolha, o campo nem vai (o servidor decide).
    const resp = numOuNull(responsavelId.value);
    if (resp === 0) corpo.responsavelId = null; else if (resp !== null) corpo.responsavelId = resp;
    if (convertido) delete corpo.status;
    const salvo = lead ? await api.put('/api/leads/' + lead.id, corpo) : await api.post('/api/leads', corpo);
    aviso('Lead salvo.');
    fechar(salvo);
}

async function converter() {
    escondido.value = true;
    const op = await abrirModal(FormConverter, { lead });
    fechar(op ? { convertido: op } : null);
}

async function excluir() {
    escondido.value = true;
    if (!await confirmar('Excluir lead', `Excluir "${lead.razaoSocial}"?`, 'Excluir', true)) return fechar(null);
    try { await api.del('/api/leads/' + lead.id); aviso('Lead excluído.'); fechar({ excluido: true }); }
    catch (e) { aviso(e.message, 'erro'); fechar(null); }
}
</script>

<template>
    <Modal v-if="!escondido">
        <h2>{{ lead ? 'Lead' : 'Novo lead' }}</h2>
        <p v-if="convertido" class="pequeno">Convertido em oportunidade. <a :href="'#/oportunidade/' + lead.oportunidadeId" @click="fechar()">Abrir oportunidade</a></p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="l-razao">Razão social</label><input id="l-razao" v-model="f.razaoSocial" name="razaoSocial" maxlength="160" required></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="l-cnpj">CNPJ</label><input id="l-cnpj" v-model="f.cnpj" name="cnpj" maxlength="20" inputmode="numeric"></div>
                <div class="campo"><label for="l-interesse">Interesse</label><input id="l-interesse" v-model="f.interesse" name="interesse" maxlength="120" list="l-interesses" placeholder="Produto de interesse">
                    <datalist id="l-interesses"><option v-for="i in opcoes.interesses" :key="i" :value="i" /></datalist></div>
            </div>
            <div class="grade-3 compacta">
                <div class="campo"><label for="l-contato">Contato</label><input id="l-contato" v-model="f.contatoNome" name="contatoNome" maxlength="120"></div>
                <div class="campo"><label for="l-tel">Telefone</label><input id="l-tel" v-model="f.telefone" name="telefone" type="tel" maxlength="30"></div>
                <div class="campo"><label for="l-email">E-mail</label><input id="l-email" v-model="f.email" name="email" type="email" maxlength="160"></div>
            </div>
            <div class="grade-3 compacta">
                <div class="campo"><label for="l-status">Status</label>
                    <select id="l-status" v-model="f.status" name="status" :disabled="convertido">
                        <option v-for="[k, n] in statusPossiveis" :key="k" :value="k">{{ n }}</option>
                    </select></div>
                <div class="campo"><label for="l-camp">Campanha</label><input id="l-camp" v-model="f.campanha" name="campanha" maxlength="80" list="l-campanhas">
                    <datalist id="l-campanhas"><option v-for="c in opcoes.campanhas" :key="c" :value="c" /></datalist></div>
                <div class="campo"><label for="l-origem">Origem</label><input id="l-origem" v-model="f.origem" name="origem" maxlength="60" list="origens">
                    <datalist id="origens"><option>Site</option><option>Indicação</option><option>Redes sociais</option><option>Evento</option><option>Prospecção ativa</option><option>Importação</option></datalist></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="l-cod">Código externo</label><input id="l-cod" v-model="f.codigoExterno" name="codigoExterno" maxlength="80" placeholder="id no outro CRM"></div>
                <div><CampoResponsavel v-model="responsavelId" rotulo="Responsável" :rodizio="rodizio" fila /></div>
            </div>
            <CamposPersonalizados v-model="extras" :defs="defs" :valores="lead?.extras" />
            <div class="campo"><label for="l-obs">Observações</label><textarea id="l-obs" v-model="f.observacoes" name="observacoes" maxlength="2000" rows="2"></textarea></div>
            <div class="botoes" style="justify-content:space-between;flex-wrap:wrap">
                <div style="display:flex;gap:8px">
                    <template v-if="lead && !convertido">
                        <button class="botao secundario" type="button" @click="converter">Gerar oportunidade</button>
                        <button class="botao perigo" type="button" @click="excluir">Excluir</button>
                    </template>
                </div>
                <div style="display:flex;gap:8px">
                    <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                    <button class="botao" type="submit" :disabled="enviando">Salvar</button>
                </div>
            </div>
        </Formulario>
    </Modal>
</template>
