<!-- Nova/editar atividade (o antigo formAtividade). Abra com `formAtividade({...})` de util/formularios.js.
     Devolve a atividade salva, ou null se cancelou.

     Props: atividade (para editar); vinculo { oportunidadeId?, contatoId?, organizacaoId?, rotulo? } fixa o vínculo;
     tipoInicial ('TAREFA' | 'LIGACAO' | 'NOTA' ...); prazoInicial ("2026-12-10T09:00", quando nasce de um dia do calendário). -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { RESULTADO_LIGACAO, TIPO_ATIVIDADE, numOuNull, paraInputDataHora } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CampoBusca from './CampoBusca.vue';
import CampoResponsavel from './CampoResponsavel.vue';

const props = defineProps({
    atividade: { type: Object, default: null },
    vinculo: { type: Object, default: () => ({}) },
    tipoInicial: { type: String, default: 'TAREFA' },
    prazoInicial: { type: String, default: null },
});
const { fechar } = useModal();
const { atividade, vinculo } = props;

const tipo0 = atividade?.tipo || props.tipoInicial;
const amanha9 = (() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d; })();
const prazoPadrao = atividade ? paraInputDataHora(atividade.prazo)
    : props.prazoInicial ? props.prazoInicial
    : (tipo0 === 'NOTA' || tipo0 === 'LIGACAO') ? '' : paraInputDataHora(new Date(amanha9.getTime() - amanha9.getTimezoneOffset() * 60000).toISOString());

const f = reactive({
    tipo: tipo0,
    resultadoLigacao: atividade?.resultadoLigacao || '',
    duracaoMin: atividade?.duracaoMin ?? '',
    titulo: atividade?.titulo || '',
    descricao: atividade?.descricao || '',
    prazo: prazoPadrao,
});
const contato = ref(null);
const responsavelId = ref(atividade?.responsavel?.id ?? null);
const escolheContato = !(vinculo.oportunidadeId || vinculo.contatoId || vinculo.organizacaoId || atividade);

async function salvar() {
    const corpo = {
        tipo: f.tipo, titulo: f.titulo, descricao: f.descricao,
        prazo: f.tipo === 'NOTA' || !f.prazo ? null : f.prazo + (f.prazo.length === 16 ? ':00' : ''),
        resultadoLigacao: f.tipo === 'LIGACAO' && f.resultadoLigacao ? f.resultadoLigacao : null,
        duracaoMin: f.tipo === 'LIGACAO' ? numOuNull(f.duracaoMin) : null,
        responsavelId: numOuNull(responsavelId.value),
        oportunidadeId: vinculo.oportunidadeId ?? atividade?.oportunidade?.id ?? null,
        contatoId: vinculo.contatoId ?? atividade?.contato?.id ?? numOuNull(contato.value?.id),
        organizacaoId: vinculo.organizacaoId ?? atividade?.organizacao?.id ?? null,
    };
    if (atividade) corpo.concluida = atividade.concluida;
    const salvo = atividade ? await api.put('/api/atividades/' + atividade.id, corpo) : await api.post('/api/atividades', corpo);
    aviso('Atividade salva.');
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>{{ atividade ? 'Editar atividade' : 'Nova atividade' }}</h2>
        <p v-if="vinculo.rotulo" class="suave pequeno" style="margin-top:-4px">{{ vinculo.rotulo }}</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><span class="rotulo">Tipo</span>
                <div class="tipos" role="radiogroup" aria-label="Tipo">
                    <label v-for="(n, v) in TIPO_ATIVIDADE" :key="v" class="tipo"><input v-model="f.tipo" type="radio" name="tipo" :value="v"><span>{{ n }}</span></label>
                </div>
            </div>
            <div v-show="f.tipo === 'LIGACAO'" class="so-ligacao grade-2 compacta">
                <div class="campo"><label for="a-res">Resultado da ligação</label>
                    <select id="a-res" v-model="f.resultadoLigacao" name="resultadoLigacao">
                        <option value="">Ainda vou ligar (agendar)</option>
                        <option v-for="(n, v) in RESULTADO_LIGACAO" :key="v" :value="v">{{ n }}</option>
                    </select></div>
                <div class="campo"><label for="a-dur">Duração (min)</label>
                    <input id="a-dur" v-model="f.duracaoMin" name="duracaoMin" type="number" min="0" max="1440"></div>
            </div>
            <div class="campo"><label for="a-titulo">Título <span class="suave">(opcional)</span></label>
                <input id="a-titulo" v-model="f.titulo" name="titulo" maxlength="160"></div>
            <div class="campo"><label for="a-desc">Descrição</label>
                <textarea id="a-desc" v-model="f.descricao" name="descricao" maxlength="4000" rows="3"></textarea></div>
            <div v-show="f.tipo !== 'NOTA'" class="campo nao-nota"><label for="a-prazo">Prazo</label>
                <input id="a-prazo" v-model="f.prazo" name="prazo" type="datetime-local">
                <div class="dica">Com prazo e sem resultado, fica na lista de pendências.</div></div>
            <CampoBusca v-if="escolheContato" v-model="contato" nome="contatoId" tipo="contatos" rotulo="Contato (opcional)" />
            <CampoResponsavel v-model="responsavelId" />
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
