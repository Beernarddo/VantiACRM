<!-- Nova/editar oportunidade (o antigo formOportunidade). Abra com `formOportunidade({...})` de util/formularios.js.
     Devolve a oportunidade salva, ou null se cancelou.

     Props: op (para editar); etapas (se a tela já tem; senão busca); inicial { etapaId?, produto?, organizacao?, contato? }
     (organizacao e contato no formato { id, nome }). -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { camposDe } from '../util/dados.js';
import { fixosIniciais, lerFixos } from '../util/campos-op.js';
import { numOuNull, paraInputData } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CampoBusca from './CampoBusca.vue';
import CampoResponsavel from './CampoResponsavel.vue';
import CamposPersonalizados from './CamposPersonalizados.vue';
import CamposProdutoTipo from './CamposProdutoTipo.vue';
import CamposValores from './CamposValores.vue';

const props = defineProps({
    op: { type: Object, default: null },
    etapas: { type: Array, default: null },
    inicial: { type: Object, default: () => ({}) },
});
const { fechar } = useModal();
const { op, inicial } = props;

const listaEtapas = props.etapas || await api.get('/api/funil/etapas');
const [produtos, defs, nomesCampos] = await Promise.all([
    api.get('/api/oportunidades/produtos').catch(() => []),
    camposDe('OPORTUNIDADE'),
    api.get('/api/funil/etapas/campos').catch(() => []),
]);

const etapa0 = inicial.etapaId ?? op?.etapa?.id;
const f = reactive({
    titulo: op?.titulo || '',
    ...fixosIniciais(op, inicial),
    previsaoFechamento: paraInputData(op?.previsaoFechamento),
    codigoExterno: op?.codigoExterno || '',
    etapaId: (listaEtapas.find(e => e.id === etapa0) || listaEtapas[0])?.id ?? '',
    origem: op?.origem || '',
});
const empresa = ref(op?.organizacao ?? inicial.organizacao ?? null);
const contato = ref(op?.contato ?? inicial.contato ?? null);
const responsavelId = ref(op?.responsavel?.id ?? null);
const extras = ref();

// Campos obrigatórios para avançar até a etapa escolhida (os do servidor valem; aqui é só o aviso).
const exige = computed(() => {
    const alvo = listaEtapas.find(e => String(e.id) === String(f.etapaId));
    const de = op ? (listaEtapas.find(e => e.id === op.etapa.id)?.ordem ?? 0) : 0;
    const chaves = op && alvo && alvo.ordem <= de ? [] : [...new Set(listaEtapas
        .filter(e => e.ordem > de && alvo && e.ordem <= alvo.ordem && (op || e.id === alvo.id))
        .flatMap(e => e.camposObrigatorios || []))];
    const nomes = chaves.map(k => (nomesCampos.find(c => c.chave === k)?.nome || k) + (k === 'itens' ? ' (na Proposta)' : ''));
    return nomes.length && op ? 'Esta etapa exige: ' + nomes.join(', ') + '.' : '';
});

async function salvar() {
    const corpo = {
        titulo: f.titulo, etapaId: numOuNull(f.etapaId),
        organizacaoId: numOuNull(empresa.value?.id), contatoId: numOuNull(contato.value?.id),
        responsavelId: numOuNull(responsavelId.value), previsaoFechamento: f.previsaoFechamento || null, origem: f.origem,
        codigoExterno: f.codigoExterno, ...lerFixos(f, op),
        extras: extras.value,
    };
    const salvo = op ? await api.put('/api/oportunidades/' + op.id, corpo) : await api.post('/api/oportunidades', corpo);
    aviso(op ? 'Oportunidade salva.' : 'Oportunidade criada.');
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>{{ op ? 'Editar oportunidade' : 'Nova oportunidade' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="f-titulo">Título</label>
                <input id="f-titulo" v-model="f.titulo" name="titulo" maxlength="160" required placeholder="Ex.: Plano anual - Padaria Central"></div>
            <CamposProdutoTipo pre="f" :form="f" :produtos="produtos" />
            <CamposValores pre="f" :form="f" />
            <div class="grade-2 compacta">
                <div class="campo"><label for="f-prev">Previsão de fechamento</label>
                    <input id="f-prev" v-model="f.previsaoFechamento" name="previsaoFechamento" type="date"></div>
                <div class="campo"><label for="f-cod">Código externo</label>
                    <input id="f-cod" v-model="f.codigoExterno" name="codigoExterno" maxlength="80" placeholder="id no outro CRM"></div>
            </div>
            <div class="campo"><label for="f-etapa">Etapa</label>
                <select id="f-etapa" v-model="f.etapaId" name="etapaId">
                    <option v-for="e in listaEtapas" :key="e.id" :value="e.id">{{ e.nome }}</option>
                </select><div class="dica aviso-exige">{{ exige }}</div></div>
            <CampoBusca v-model="empresa" nome="organizacaoId" tipo="organizacoes" rotulo="Empresa" />
            <CampoBusca v-model="contato" nome="contatoId" tipo="contatos" rotulo="Contato" dica="Sem empresa escolhida, usa a do contato." />
            <CamposPersonalizados v-model="extras" :defs="defs" :valores="op?.extras" />
            <CampoResponsavel v-model="responsavelId" />
            <div class="campo"><label for="f-origem">Origem</label>
                <input id="f-origem" v-model="f.origem" name="origem" maxlength="60" list="origens" placeholder="Ex.: Indicação, Site, Evento">
                <datalist id="origens"><option>Indicação</option><option>Site</option><option>Prospecção ativa</option><option>Evento</option><option>Redes sociais</option><option>Cliente antigo</option></datalist></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ op ? 'Salvar' : 'Criar oportunidade' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
