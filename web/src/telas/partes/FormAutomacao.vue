<!-- Modal "Nova automação" / "Editar automação" (o antigo formAutomacao de telas/automacoes.js).
     abrirModal(FormAutomacao, { opcoes: { etapas, campos, modelos, usuarios }, automacao }) -> true se salvou | false -->
<script setup>
import { computed, reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import { ACOES, TIPOS } from './automacoes.js';

const props = defineProps({
    opcoes: { type: Object, required: true },
    automacao: { type: Object, default: null },
});
const { fechar } = useModal();
const a = props.automacao;
const { etapas, campos, modelos, usuarios } = props.opcoes;

// Num <select>, valor que não está na lista cai na primeira opção (como o navegador fazia no antigo).
const naLista = (lista, valor, chave = 'id') => (lista.some(o => o[chave] === valor) ? valor : lista[0]?.[chave] ?? '');

const tipoInicial = a?.tipo || Object.keys(TIPOS)[0];
const f = reactive({
    tipo: tipoInicial,
    dias: a?.dias ?? 3,
    etapaId: naLista(etapas, a?.etapaId),
    campo: naLista(campos, a?.campo, 'chave'),
    acao: TIPOS[tipoInicial].acoes.includes(a?.acao) ? a.acao : TIPOS[tipoInicial].acoes[0],
    titulo: (a?.acao === 'TAREFA' || !a ? a?.titulo || '' : '') || TIPOS[tipoInicial].titulo,
    usuarioId: naLista(usuarios, a?.usuarioId),
    etapaDestinoId: naLista(etapas, a?.etapaDestinoId),
    modeloId: naLista(modelos, a?.modeloId),
    prazoDias: a?.prazoDias ?? 1,
});
const t = computed(() => TIPOS[f.tipo]);

/** Trocou o "Quando": a ação e o título voltam para o padrão do gatilho. */
function trocouTipo(tipo) {
    f.tipo = tipo;
    f.acao = TIPOS[tipo].acoes[0];
    f.titulo = TIPOS[tipo].titulo;
}

async function salvar() {
    const corpo = { tipo: f.tipo, acao: f.acao, dias: Number(f.dias) || null, etapaId: Number(f.etapaId) || null,
        campo: f.campo || null, usuarioId: Number(f.usuarioId) || null, etapaDestinoId: Number(f.etapaDestinoId) || null,
        modeloId: Number(f.modeloId) || null, titulo: f.titulo, prazoDias: f.prazoDias === '' ? 0 : Number(f.prazoDias),
        ativo: a ? a.ativo : true };
    if (a) await api.put('/api/automacoes/' + a.id, corpo); else await api.post('/api/automacoes', corpo);
    aviso('Automação salva.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ a ? 'Editar automação' : 'Nova automação' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="au-tipo">Quando</label>
                <select id="au-tipo" name="tipo" :disabled="!!a" @change="trocouTipo($event.target.value)">
                    <option v-for="(tp, k) in TIPOS" :key="k" :value="k" :selected="k === f.tipo">{{ tp.nome }}</option></select>
                <div class="dica">{{ t.ajuda }}</div></div>
            <div v-show="t.dias" class="campo"><label for="au-dias">Dias parado</label><input id="au-dias" v-model="f.dias" name="dias" type="number" min="1" max="365"></div>
            <div v-show="t.etapa" class="campo"><label for="au-etapa">Etapa</label><select id="au-etapa" v-model="f.etapaId" name="etapaId">
                <option v-for="e in etapas" :key="e.id" :value="e.id">{{ e.nome }}</option></select></div>
            <div v-show="t.campo" class="campo"><label for="au-campo">Campo</label><select id="au-campo" v-model="f.campo" name="campo">
                <option v-for="c in campos" :key="c.chave" :value="c.chave">{{ c.nome }}</option></select></div>
            <div class="campo"><label for="au-acao">Fazer</label><select id="au-acao" v-model="f.acao" name="acao">
                <option v-for="k in t.acoes" :key="k" :value="k">{{ ACOES[k] }}</option></select></div>
            <div v-show="f.acao === 'TAREFA'" class="campo"><label for="au-titulo">Título da tarefa</label><input id="au-titulo" v-model="f.titulo" name="titulo" maxlength="160">
                <div class="dica">Pode usar {cliente}, {oportunidade} e {lead}.</div></div>
            <div v-show="f.acao === 'RESPONSAVEL'" class="campo"><label for="au-usuario">Novo responsável</label><select id="au-usuario" v-model="f.usuarioId" name="usuarioId">
                <option v-for="u in usuarios" :key="u.id" :value="u.id">{{ u.nome }}</option></select>
                <div class="dica">Ex.: pré-venda qualificou → passa para o vendedor; venda ganha → passa para o pós-venda.</div></div>
            <div v-show="f.acao === 'ETAPA'" class="campo"><label for="au-destino">Mover para</label><select id="au-destino" v-model="f.etapaDestinoId" name="etapaDestinoId">
                <option v-for="e in etapas" :key="e.id" :value="e.id">{{ e.nome }}</option></select></div>
            <div v-show="f.acao === 'MENSAGEM'" class="campo"><label for="au-modelo">Modelo</label><select id="au-modelo" v-model="f.modeloId" name="modeloId">
                <template v-if="modelos.length"><option v-for="m in modelos" :key="m.id" :value="m.id">{{ m.canal === 'EMAIL' ? 'E-mail' : 'WhatsApp' }} · {{ m.nome }}</option></template>
                <option v-else value="">Nenhum modelo cadastrado</option></select>
                <div class="dica">Cria uma atividade para o responsável com o texto do modelo já preenchido (nome do contato, empresa...), pronta para enviar.</div></div>
            <div v-show="f.acao === 'TAREFA' || f.acao === 'MENSAGEM'" class="campo"><label for="au-prazo">Prazo (dias depois)</label><input id="au-prazo" v-model="f.prazoDias" name="prazoDias" type="number" min="0" max="90">
                <div class="dica">0 = para hoje.</div></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
