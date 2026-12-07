<!-- Ficha da oportunidade (#/oportunidade/{id}): etapas, ganhar/perder, proposta, anexos, atividades e
     histórico. (de telas/oportunidade.js) O editor dos itens da proposta é o modal partes/EditarItens.vue. -->
<script setup>
import { computed, inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { camposDe } from '@/util/dados.js';
import { reais, data, dataHora, diasDesde } from '@/util/formato.js';
import { abrirModal, confirmar, formOportunidade, formAtividade, formPerder } from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import ListaAtividades from '@/componentes/ListaAtividades.vue';
import MostrarCampos from '@/componentes/MostrarCampos.vue';
import BlocoAnexos from '@/componentes/BlocoAnexos.vue';
import EditarItens from './partes/EditarItens.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const CATEGORIAS = { PIPELINE: 'Pipeline', MELHOR_CASO: 'Melhor caso', COMPROMISSO: 'Compromisso', OMITIDA: 'Fora da previsão' };
const REGISTRAR = [['TAREFA', '+ Tarefa'], ['LIGACAO', '+ Ligação'], ['REUNIAO', '+ Reunião'], ['NOTA', '+ Nota']];
const pct = v => String(Number(v)).replace('.', ',') + '%';
const numero = v => Number(v).toLocaleString('pt-BR');

const id = Number(props.params[0]);
const buscar = () => Promise.all([
    api.get('/api/oportunidades/' + id), camposDe('OPORTUNIDADE'),
    sessao.temModulo('propostas') ? api.get('/api/oportunidades/' + id + '/itens') : null,
    api.get('/api/funil/etapas/campos').catch(() => []),
]);
const tudo = ref(await buscar());
/** Muda a cada releitura: o <select> da previsão é refeito e volta a mostrar o que o servidor tem. */
const vez = ref(0);
/** Ganhar/Reabrir em andamento: o botão fica desabilitado até a ficha ser relida. */
const ocupado = ref(false);
async function recarregar() {
    try { tudo.value = await buscar(); } catch (e) { aviso(e.message, 'erro'); }
    vez.value++;
    ocupado.value = false;
}

const d = computed(() => tudo.value[0]);
const defs = computed(() => tudo.value[1]);
const itens = computed(() => tudo.value[2]);
const nomesCampos = computed(() => tudo.value[3]);
const o = computed(() => d.value.oportunidade);
const aberta = computed(() => o.value.status === 'ABERTA');
const idxAtual = computed(() => d.value.etapas.findIndex(e => e.id === o.value.etapa.id));
const pendentes = computed(() => d.value.atividades.filter(a => !a.concluida));
const feitas = computed(() => d.value.atividades.filter(a => a.concluida));

const produto = computed(() => sessao.campoOp('produto'));
const tipo = computed(() => sessao.campoOp('tipo'));
const valoresFixos = computed(() => ['mensalidade', 'instalacao']
    .filter(k => sessao.campoOp(k).visivel && o.value[k] != null)
    .map(k => ({ k, rotulo: sessao.campoOp(k).rotulo, valor: o.value[k] })));

/** Playbook da etapa atual e o que a próxima etapa exige. */
const playbook = computed(() => {
    const atual = d.value.etapas[idxAtual.value], prox = d.value.etapas[idxAtual.value + 1];
    const exige = (prox?.camposObrigatorios || []).map(k => nomesCampos.value.find(c => c.chave === k)?.nome || k);
    if (!atual?.playbook && !exige.length) return null;
    return { atual, prox, exige };
});

const situacao = computed(() => {
    const op = o.value;
    if (aberta.value) return `Nesta etapa há ${diasDesde(op.etapaDesde)} dia(s) · última atividade ${op.diasSemAtividade === 0 ? 'hoje' : `há ${op.diasSemAtividade} dia(s)`}. Clique em outra etapa para mover.`;
    if (op.status === 'GANHA') return `Ganha em ${dataHora(op.fechadaEm)}.`;
    return `Perdida em ${dataHora(op.fechadaEm)}. Motivo: ${op.motivoPerda || '—'}${op.detalhePerda ? ' — ' + op.detalhePerda : ''}`;
});

// ---------- ações ----------
async function mudarCategoria(ev) {
    try { await api.put(`/api/oportunidades/${id}/categoria`, { categoria: ev.target.value }); aviso('Previsão atualizada.'); }
    catch (err) { aviso(err.message, 'erro'); }
    recarregar();
}

const apObs = ref('');
async function decidir(aprovar) {
    try {
        await api.post(`/api/oportunidades/${id}/aprovacao`, { aprovar, observacao: apObs.value || '' });
        aviso(aprovar ? 'Desconto aprovado.' : 'Desconto recusado.');
        apObs.value = '';
        recarregar();
    } catch (err) { aviso(err.message, 'erro'); }
}

async function editarItens() {
    if (await abrirModal(EditarItens, { id, atual: itens.value })) recarregar();
}

async function acao(fn) {
    ocupado.value = true;
    try { await fn(); } catch (e) { aviso(e.message, 'erro'); }
    recarregar();
}
const ganhar = () => acao(async () => { await api.post(`/api/oportunidades/${id}/ganhar`); aviso('Venda ganha. Parabéns!'); });
const reabrir = () => acao(async () => { await api.post(`/api/oportunidades/${id}/reabrir`); aviso('Oportunidade reaberta.'); });

async function perder() {
    if (await formPerder(o.value)) { aviso('Marcada como perdida.'); recarregar(); }
}
async function editar() {
    if (await formOportunidade({ op: o.value, etapas: d.value.etapas })) recarregar();
}
async function excluir() {
    if (!await confirmar('Excluir oportunidade', `"${o.value.titulo}" e o histórico dela serão apagados. As atividades continuam, sem o vínculo.`, 'Excluir', true)) return;
    try { await api.del('/api/oportunidades/' + id); aviso('Oportunidade excluída.'); app.ir('oportunidades'); }
    catch (e) { aviso(e.message, 'erro'); }
}
async function moverPara(etapaId) {
    try { await api.post(`/api/oportunidades/${id}/etapa`, { etapaId }); aviso('Etapa atualizada.'); }
    catch (e) {
        aviso(e.message, 'erro');
        // Faltam campos obrigatórios: abre a edição já com a etapa nova escolhida.
        if (e.status === 422 && await formOportunidade({ op: o.value, etapas: d.value.etapas, inicial: { etapaId } })) aviso('Etapa atualizada.');
    }
    recarregar();
}
async function registrar(tipoInicial) {
    if (await formAtividade({ tipoInicial, vinculo: { oportunidadeId: id, rotulo: o.value.titulo } })) recarregar();
}
</script>

<template>
    <a class="voltar" href="#/pipeline">← Pipeline</a>
    <div class="cartao">
        <div class="cabecalho" style="margin-bottom:0">
            <div>
                <div class="titulo-ficha"><h1>{{ o.titulo }}</h1><Selo tipo="status" :valor="o.status" />
                    <span v-if="o.esfriando" class="selo frio" :title="`Sem atividade há ${o.diasSemAtividade} dia(s)`">Esfriando · {{ o.diasSemAtividade }} dias</span></div>
                <div class="valor-grande" style="margin-top:6px">{{ reais(o.valor) }}</div>
                <a v-if="o.organizacao" :href="'#/organizacao/' + o.organizacao.id">{{ o.organizacao.nome }}</a>
            </div>
            <div class="acoes-ficha">
                <template v-if="aberta">
                    <button class="botao" type="button" :disabled="ocupado" @click="ganhar">Ganhou</button>
                    <button class="botao perigo" type="button" @click="perder">Perdeu</button>
                </template>
                <button v-else class="botao secundario" type="button" :disabled="ocupado" @click="reabrir">Reabrir</button>
                <button class="botao secundario" type="button" @click="editar">Editar</button>
                <button v-if="sessao.gerencia" class="botao secundario" type="button" @click="excluir">Excluir</button>
            </div>
        </div>
        <div class="trilha-etapas" role="group" aria-label="Etapas do funil">
            <button v-for="(e, i) in d.etapas" :key="e.id" type="button" :data-etapa="e.id"
                    :class="i === idxAtual ? 'atual' : i < idxAtual ? 'passou' : ''"
                    :disabled="!aberta || i === idxAtual" :title="aberta && i !== idxAtual ? 'Mover para ' + e.nome : e.nome"
                    :aria-current="i === idxAtual ? 'step' : null" @click="moverPara(Number(e.id))">{{ e.nome }}</button>
        </div>
        <p class="suave pequeno" style="margin:6px 0 0">{{ situacao }}</p>
        <div v-if="aberta && playbook" class="playbook">
            <div v-if="playbook.atual.playbook"><strong>Playbook · {{ playbook.atual.nome }}</strong><p>{{ playbook.atual.playbook }}</p></div>
            <div v-if="playbook.exige.length" class="pequeno"><strong>Para avançar para "{{ playbook.prox.nome }}":</strong> {{ playbook.exige.join(', ') }}.</div>
        </div>
    </div>

    <div class="ficha">
        <div>
            <section v-if="itens" class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Proposta</h2>
                    <div class="acoes-ficha">
                        <button v-if="aberta" class="botao secundario mini" type="button" @click="editarItens">{{ itens.itens.length ? 'Editar itens' : '+ Itens da proposta' }}</button>
                        <button v-if="o.aprovacao === 'PENDENTE' || o.aprovacao === 'RECUSADA'" class="botao mini" type="button" disabled title="Aguardando a aprovação do desconto">Gerar proposta (PDF)</button>
                        <a v-else class="botao mini" :href="'#/proposta/' + id">Gerar proposta (PDF)</a>
                    </div></div>

                <!-- Desconto acima do limite: aguardando (gestão decide aqui), recusado ou aprovado. -->
                <div v-if="o.aprovacao === 'APROVADA'" class="aprovacao ok">✓ Desconto de até {{ pct(o.aprovacaoDesconto) }} aprovado{{ o.aprovacaoObs ? ': ' + o.aprovacaoObs : '.' }}</div>
                <div v-else-if="o.aprovacao === 'RECUSADA'" class="aprovacao recusada"><strong>Desconto de {{ pct(o.aprovacaoDesconto) }} recusado.</strong>
                    <template v-if="o.aprovacaoObs"> Motivo: {{ o.aprovacaoObs }}.</template> Ajuste os itens da proposta para gerar o PDF.</div>
                <div v-else-if="o.aprovacao" class="aprovacao pendente">
                    <div><strong>Desconto de {{ pct(o.aprovacaoDesconto) }} aguardando aprovação.</strong>
                        Passou do limite de quem montou a proposta; o PDF sai depois de aprovado.</div>
                    <div v-if="sessao.gerencia" class="decidir">
                        <input id="ap-obs" v-model="apObs" maxlength="300" placeholder="Observação (obrigatória para recusar)" aria-label="Observação da aprovação">
                        <button class="botao mini" type="button" @click="decidir(true)">Aprovar</button>
                        <button class="botao perigo mini" type="button" @click="decidir(false)">Recusar</button></div>
                </div>

                <p v-if="!itens.itens.length" class="suave">Sem itens. Adicione os produtos do Portfólio para montar a proposta e calcular os valores.</p>
                <template v-else>
                    <div class="tabela-rolagem"><table>
                        <thead><tr><th>Item</th><th class="num">Qtd.</th><th class="num">Mensal</th><th class="num opcional">Instalação</th></tr></thead>
                        <tbody><tr v-for="(i, n) in itens.itens" :key="n"><td>{{ i.descricao }}<template v-if="Number(i.descontoPct)">{{ ' ' }}<span class="selo">-{{ numero(i.descontoPct) }}%</span></template></td>
                            <td class="num">{{ numero(i.quantidade) }}</td><td class="num">{{ reais(i.totalMensal) }}</td><td class="num opcional">{{ reais(i.totalInstalacao) }}</td></tr></tbody>
                    </table></div>
                    <p class="pequeno" style="margin:8px 0 0"><strong>{{ reais(itens.mensalidade) }}</strong>/mês × {{ itens.prazoMeses }} meses + {{ reais(itens.instalacao) }} de instalação = <strong>{{ reais(itens.valorTotal) }}</strong></p>
                </template>
            </section>
            <section class="cartao" data-anexos><BlocoAnexos :alvo="{ oportunidadeId: id }" /></section>
            <section class="cartao">
                <h2>Atividades</h2>
                <div class="registrar">
                    <button v-for="[k, nome] in REGISTRAR" :key="k" class="botao secundario mini" type="button" :data-registrar="k" @click="registrar(k)">{{ nome }}</button>
                </div>
                <h3 class="pequeno suave" style="margin-top:16px">PENDENTES</h3>
                <ListaAtividades :atividades="pendentes" vazio="Nenhuma pendência. Agende o próximo passo." @mudou="recarregar" />
                <h3 class="pequeno suave" style="margin-top:20px">FEITAS</h3>
                <ListaAtividades :atividades="feitas" vazio="Nada registrado ainda." @mudou="recarregar" />
            </section>
        </div>
        <aside class="lado">
            <section class="cartao">
                <h3>Dados</h3>
                <dl class="dados">
                    <div><dt>Etapa</dt><dd>{{ o.etapa.nome }} · chance {{ o.probabilidade }}%</dd></div>
                    <div v-if="aberta"><dt><label for="op-cat">Previsão de vendas</label></dt><dd>
                        <select id="op-cat" :key="vez" data-categoria class="mini" @change="mudarCategoria">
                            <option v-for="(n, k) in CATEGORIAS" :key="k" :value="k" :selected="k === o.categoria">{{ n }}</option></select></dd></div>
                    <div v-if="produto.visivel || (tipo.visivel && o.tipo)">
                        <dt>{{ produto.visivel ? produto.rotulo : tipo.rotulo }}</dt>
                        <dd>{{ produto.visivel ? o.produto || '—' : '' }}<template v-if="o.tipo && tipo.visivel">{{ ' ' }}<span class="selo">{{ o.tipo }}</span></template></dd></div>
                    <div v-for="v in valoresFixos" :key="v.k"><dt>{{ v.rotulo }}</dt><dd>{{ reais(v.valor) }}</dd></div>
                    <div v-if="o.codigoExterno"><dt>Código externo</dt><dd>{{ o.codigoExterno }}</dd></div>
                    <div v-if="o.leadId"><dt>Origem no CRM</dt><dd>Gerada a partir de um lead</dd></div>
                    <div><dt>Responsável</dt><dd>{{ o.responsavel.nome }}</dd></div>
                    <div><dt>Contato</dt><dd><a v-if="o.contato" :href="'#/contato/' + o.contato.id">{{ o.contato.nome }}</a><template v-else>—</template></dd></div>
                    <div><dt>Empresa</dt><dd><a v-if="o.organizacao" :href="'#/organizacao/' + o.organizacao.id">{{ o.organizacao.nome }}</a><template v-else>—</template></dd></div>
                    <div><dt>Previsão de fechamento</dt><dd :class="{ atrasada: o.previsaoVencida }">{{ data(o.previsaoFechamento) }}<template v-if="o.previsaoVencida">{{ ' ' }}<span class="selo vermelho">vencida</span></template></dd></div>
                    <div><dt>Origem</dt><dd>{{ o.origem || '—' }}</dd></div>
                    <MostrarCampos :defs="defs" :valores="o.extras" />
                    <div><dt>Criada em</dt><dd>{{ dataHora(o.criadoEm) }}</dd></div>
                </dl>
            </section>
            <section class="cartao">
                <h3>Histórico</h3>
                <ul class="historico">
                    <li v-for="(h, i) in d.historico" :key="i">{{ h.texto }}<div class="meta">{{ h.usuario.nome }} · {{ dataHora(h.criadoEm) }}</div></li>
                </ul>
            </section>
        </aside>
    </div>
</template>
