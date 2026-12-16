<!-- Ficha do contato (#/contato/12): atividades, oportunidades e dados da pessoa (de telas/contato.js). -->
<script setup>
import { inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { camposDe } from '@/util/dados.js';
import { dataHora } from '@/util/formato.js';
import { formContato, formOportunidade, formAtividade, confirmar } from '@/util/formularios.js';
import ListaAtividades from '@/componentes/ListaAtividades.vue';
import MostrarCampos from '@/componentes/MostrarCampos.vue';
import TabelaOps from './partes/TabelaOps.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const id = Number(props.params[0]);
const [inicial, defs] = await Promise.all([api.get('/api/contatos/' + id), camposDe('CONTATO')]);
const d = ref(inicial);
async function recarregar() {
    try { d.value = await api.get('/api/contatos/' + id); } catch (e) { aviso(e.message, 'erro'); }
}

async function registrar(tipoInicial) {
    if (await formAtividade({ tipoInicial, vinculo: { contatoId: id, rotulo: d.value.contato.nome } })) recarregar();
}
async function editar() { if (await formContato(d.value.contato)) recarregar(); }
async function novaOportunidade() {
    const c = d.value.contato;
    const op = await formOportunidade({ inicial: { contato: { id: c.id, nome: c.nome }, organizacao: c.organizacao } });
    if (op) app.ir('oportunidade/' + op.id);
}
async function excluir() {
    if (!await confirmar('Excluir contato', `Excluir "${d.value.contato.nome}"? Só é possível se não houver oportunidades nem atividades ligadas.`, 'Excluir', true)) return;
    try { await api.del('/api/contatos/' + id); aviso('Contato excluído.'); app.ir('relacionamento/contatos'); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <a class="voltar" href="#/relacionamento/contatos">← Contatos</a>
    <div class="cabecalho">
        <div>
            <h1>{{ d.contato.nome }}</h1>
            <p class="suave">{{ [d.contato.cargo, d.contato.organizacao?.nome].filter(Boolean).join(' · ') || 'Sem empresa' }}</p>
        </div>
        <div class="acoes-ficha">
            <button class="botao" type="button" @click="novaOportunidade">Nova oportunidade</button>
            <button v-if="d.podeEditar" class="botao secundario" type="button" @click="editar">Editar</button>
            <button v-if="sessao.gerencia && d.podeExcluir" class="botao secundario" type="button" @click="excluir">Excluir</button>
        </div>
    </div>
    <div class="ficha">
        <div>
            <section class="cartao">
                <h2>Atividades</h2>
                <div class="registrar">
                    <button class="botao secundario mini" type="button" @click="registrar('LIGACAO')">+ Ligação</button>
                    <button class="botao secundario mini" type="button" @click="registrar('WHATSAPP')">+ WhatsApp</button>
                    <button class="botao secundario mini" type="button" @click="registrar('TAREFA')">+ Tarefa</button>
                    <button class="botao secundario mini" type="button" @click="registrar('NOTA')">+ Nota</button>
                </div>
                <ListaAtividades :atividades="d.atividades" @mudou="recarregar" />
            </section>
            <section class="cartao">
                <h2>Oportunidades</h2>
                <TabelaOps :ops="d.oportunidades" />
            </section>
        </div>
        <aside class="lado">
            <section class="cartao">
                <h3>Dados</h3>
                <dl class="dados">
                    <div><dt>Telefone</dt><dd><a v-if="d.contato.telefone" :href="'tel:' + d.contato.telefone.replace(/[^\d+]/g, '')">{{ d.contato.telefone }}</a><template v-else>—</template></dd></div>
                    <div><dt>E-mail</dt><dd><a v-if="d.contato.email" :href="'mailto:' + d.contato.email">{{ d.contato.email }}</a><template v-else>—</template></dd></div>
                    <div><dt>Empresa</dt><dd><a v-if="d.contato.organizacao" :href="'#/organizacao/' + d.contato.organizacao.id">{{ d.contato.organizacao.nome }}</a><template v-else>—</template></dd></div>
                    <div><dt>Responsável</dt><dd>{{ d.contato.responsavel?.nome || '—' }}</dd></div>
                    <MostrarCampos :defs="defs" :valores="d.contato.extras" />
                    <div v-if="d.contato.observacoes"><dt>Observações</dt><dd style="white-space:pre-wrap">{{ d.contato.observacoes }}</dd></div>
                    <div><dt>Cadastrado em</dt><dd>{{ dataHora(d.contato.criadoEm) }}</dd></div>
                </dl>
            </section>
        </aside>
    </div>
</template>
