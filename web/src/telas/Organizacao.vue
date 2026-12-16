<!-- Ficha do cliente (#/organizacao/12), como a ficha do Pós Venda do Nexo: pós-venda, contatos do cliente,
     registrar contato + histórico de relacionamento, quem mudou o quê, matriz e filiais, anexos, oportunidades
     e atividades (de telas/organizacao.js). -->
<script setup>
import { computed, inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { camposDe } from '@/util/dados.js';
import { reais, data, dataHora, cnpjFmt, SITUACAO } from '@/util/formato.js';
import {
    abrirModal, confirmar, formOrganizacao, formContato, formOportunidade, formAtividade, formPosVenda,
    formRelacionamento, enviarMensagem, mesclar,
} from '@/util/formularios.js';
import Selo from '@/componentes/Selo.vue';
import BotoesContato from '@/componentes/BotoesContato.vue';
import ListaAtividades from '@/componentes/ListaAtividades.vue';
import MostrarCampos from '@/componentes/MostrarCampos.vue';
import BlocoAnexos from '@/componentes/BlocoAnexos.vue';
import TabelaOps from './partes/TabelaOps.vue';
import FormMatriz from './partes/FormMatriz.vue';
import ContratosCliente from './partes/ContratosCliente.vue';
import FaturamentoCliente from './partes/FaturamentoCliente.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const linkSite = s => (/^https?:\/\//i.test(s) ? s : 'https://' + s);
const ROTULO = {
    farol: 'Farol', periodicidade: 'Periodicidade', statusPosVenda: 'Status do pós-venda', potencial: 'Potencial',
    share: 'Share', quantidadePa: 'Qtd. de PA', comentario: 'Comentário', situacao: 'Situação', responsavel: 'Responsável',
};
/** Valor de um campo no "Quem mudou o quê", como texto. null = vazio (a tela escreve "vazio" em itálico). */
const valorCampo = (campo, v) => {
    if (v == null || v === '') return null;
    if (campo === 'potencial') return reais(v);
    if (campo === 'share') return v + '%';
    if (campo === 'situacao') return SITUACAO[v] || v;
    return v.length > 80 ? v.slice(0, 80) + '…' : v;
};

const id = Number(props.params[0]);
const [inicial, defs] = await Promise.all([api.get('/api/organizacoes/' + id), camposDe('CLIENTE')]);
const d = ref(inicial);
const o = computed(() => d.value.organizacao);
/** { id, nome } do cliente, para os formulários que só precisam disso. */
const resumo = computed(() => ({ id: o.value.id, nome: o.value.nome }));

async function recarregar() {
    try { d.value = await api.get('/api/organizacoes/' + id); } catch (e) { aviso(e.message, 'erro'); }
}

async function registrar(opcoes = {}) { if (await formRelacionamento(o.value, d.value.contatos, opcoes)) recarregar(); }
async function editarPosVenda() { if (await formPosVenda(o.value)) recarregar(); }
async function editar() { if (await formOrganizacao(o.value)) recarregar(); }
async function novoContato() { if (await formContato(null, { organizacao: resumo.value })) recarregar(); }
async function editarContato(c) { if (await formContato(c)) recarregar(); }

// Ligou, chamou no WhatsApp ou mandou e-mail: já abre o "Registrar contato" com o tipo certo.
// WhatsApp e e-mail abrem o "Enviar mensagem" com modelos (e registram sozinhos).
async function aoContatar(c, tipo, destino, ev) {
    if (tipo === 'WhatsApp' || tipo === 'E-mail') {
        ev.preventDefault();
        if (await enviarMensagem({ canal: tipo === 'WhatsApp' ? 'WHATSAPP' : 'EMAIL', destino, contato: { id: c.id, nome: c.nome }, org: resumo.value })) recarregar();
        return;
    }
    // Quem só pode olhar o cliente (não é o responsável nem o gestor dele) liga, mas não registra.
    if (d.value.podeEditar) setTimeout(() => registrar({ tipoInicial: tipo, contatoId: c.id }), 300);
}

async function apagarRegistro(r) {
    if (!await confirmar('Apagar registro', 'O registro sai do histórico do cliente.', 'Apagar', true)) return;
    try { await api.del('/api/relacionamentos/' + r.id); aviso('Registro apagado.'); recarregar(); }
    catch (e) { aviso(e.message, 'erro'); }
}
async function novaOportunidade() {
    const op = await formOportunidade({ inicial: { organizacao: resumo.value } });
    if (op) app.ir('oportunidade/' + op.id);
}
async function novaAtividade(tipoInicial) {
    if (await formAtividade({ tipoInicial, vinculo: { organizacaoId: id, rotulo: o.value.nome } })) recarregar();
}
async function definirMatriz() {
    if (await abrirModal(FormMatriz, { org: resumo.value, atual: d.value.matriz })) recarregar();
}
async function mesclarDuplicado() { if (await mesclar(o.value)) recarregar(); }
async function excluir() {
    if (!await confirmar('Excluir cliente', `Excluir "${o.value.nome}"? Só é possível sem contatos, oportunidades, atividades e relacionamento. Para tirar da carteira, use a situação Inativo.`, 'Excluir', true)) return;
    try { await api.del('/api/organizacoes/' + id); aviso('Cliente excluído.'); app.ir('relacionamento/carteira'); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <a class="voltar" href="#/relacionamento/carteira">← Carteira</a>
    <div class="cabecalho" style="margin-bottom:12px">
        <div>
            <h1>{{ o.nome }}</h1>
            <p class="suave" style="margin:2px 0 8px">{{ [o.nomeFantasia, cnpjFmt(o.documento)].filter(Boolean).join(' · ') || ' ' }}</p>
            <div class="acoes-ficha"><Selo tipo="situacao" :valor="o.situacao" /> <Selo tipo="farol" :valor="o.farol" /></div>
        </div>
        <div class="acoes-ficha">
            <button v-if="d.podeEditar" class="botao" type="button" @click="registrar()">Registrar contato</button>
            <button class="botao secundario" type="button" @click="novaOportunidade">Nova oportunidade</button>
            <button v-if="d.podeEditar" class="botao secundario" type="button" @click="editar">Editar cadastro</button>
            <template v-if="sessao.gerencia && d.podeExcluir">
                <button class="botao secundario" type="button" title="Juntar um cadastro duplicado neste" @click="mesclarDuplicado">Mesclar duplicado</button>
                <button class="botao secundario" type="button" @click="excluir">Excluir</button>
            </template>
        </div>
    </div>

    <p v-if="!d.podeEditar" class="suave pequeno so-leitura">Você pode consultar este cliente, mas só {{ o.responsavel?.nome || 'o responsável' }} (ou o gestor dele) altera o cadastro, os contatos e o relacionamento.</p>

    <div class="grade-info cartao">
        <div><span>Responsável</span><strong>{{ o.responsavel?.nome || '—' }}</strong></div>
        <div><span>Cliente desde</span><strong>{{ o.clienteDesde ? data(o.clienteDesde) : '—' }}</strong></div>
        <div><span>Periodicidade de contato</span><strong>{{ o.periodicidade || '—' }}</strong></div>
        <div><span>Último contato</span><strong :class="{ atrasada: o.foraDaPeriodicidade }">{{ o.ultimoContato ? data(o.ultimoContato) : 'nunca' }}{{ o.foraDaPeriodicidade ? ' · fora da periodicidade' : '' }}</strong></div>
    </div>

    <div class="ficha">
        <div>
            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:12px"><h2 style="margin:0">Pós-venda</h2>
                    <button v-if="d.podeEditarPosVenda" class="botao secundario mini" type="button" @click="editarPosVenda">Editar</button></div>
                <div class="grade-pv">
                    <div><span>Farol</span><Selo tipo="farol" :valor="o.farol" /></div>
                    <div><span>Periodicidade</span><strong>{{ o.periodicidade || '—' }}</strong></div>
                    <div><span>Status do pós-venda</span><strong>{{ o.statusPosVenda || '—' }}</strong></div>
                    <div><span>Potencial</span><strong>{{ o.potencial != null ? reais(o.potencial) : '—' }}</strong></div>
                    <div><span>Share</span><strong>{{ o.share != null ? o.share + '%' : '—' }}</strong></div>
                    <div><span>Qtd. de PA</span><strong>{{ o.quantidadePa ?? '—' }}</strong></div>
                </div>
                <div class="pv-comentario"><span>Comentário</span><div><template v-if="o.comentarioPosVenda">{{ o.comentarioPosVenda }}</template><i v-else class="suave">sem comentário</i></div></div>
                <details v-if="d.alteracoes.length" class="alteracoes">
                    <summary>Quem mudou o quê ({{ d.alteracoes.length }})</summary>
                    <div v-for="(a, i) in d.alteracoes" :key="i" class="alteracao">
                        <div class="suave pequeno">{{ dataHora(a.data) }} · <strong>{{ a.autor.nome }}</strong></div>
                        <div><span class="suave">{{ ROTULO[a.campo] || a.campo }}:</span>{{ ' ' }}<template v-if="a.campo === 'comentario'">{{ a.depois ? `alterado para “${valorCampo(a.campo, a.depois)}”` : 'apagado' }}</template>
                            <template v-else><template v-if="a.antes">{{ valorCampo(a.campo, a.antes) }} → </template><strong><template
                                v-if="valorCampo(a.campo, a.depois) != null">{{ valorCampo(a.campo, a.depois) }}</template><i v-else class="suave">vazio</i></strong></template></div>
                    </div>
                </details>
            </section>

            <ContratosCliente :organizacao-id="id" @mudou="recarregar" />

            <FaturamentoCliente :organizacao-id="id" />

            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Contatos do cliente</h2>
                    <button v-if="d.podeEditar" class="botao secundario mini" type="button" @click="novoContato">+ Contato</button></div>
                <ul v-if="d.contatos.length" class="atividades">
                    <li v-for="c in d.contatos" :key="c.id" class="atividade" :data-contato="c.id"><div class="corpo">
                        <div><a class="forte" :href="'#/contato/' + c.id" style="font-weight:600">{{ c.nome }}</a><template
                            v-for="p in c.papeis" :key="p">{{ ' ' }}<span class="selo" :class="{ azul: p === 'Legal' }">{{ p }}</span></template></div>
                        <div v-if="c.cargo || c.departamento" class="suave pequeno">{{ [c.cargo, c.departamento].filter(Boolean).join(' · ') }}</div>
                        <div class="acoes-contato"><BotoesContato :contato="c" @acao="(tipo, destino, ev) => aoContatar(c, tipo, destino, ev)" /><span
                            v-if="!c.celular && !c.telefone && !c.email" class="suave pequeno">sem telefone nem e-mail</span></div>
                    </div>
                    <button v-if="d.podeEditar" class="botao secundario mini" type="button" @click="editarContato(c)">Editar</button></li>
                </ul>
                <p v-else class="suave">Nenhuma pessoa de contato. Cadastre quem decide, quem paga e quem usa.</p>
            </section>

            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Relacionamento</h2>
                    <button v-if="d.podeEditar" class="botao mini" type="button" @click="registrar()">+ Registrar contato</button></div>
                <ul v-if="d.relacionamentos.length" class="historico-rel">
                    <li v-for="r in d.relacionamentos" :key="r.id">
                        <div class="topo-rel"><strong>{{ data(r.data) }}</strong> · {{ r.tipo }}{{ r.contato ? ` · com ${r.contato.nome}` : '' }}
                            <span class="suave"> · {{ r.autor.nome }}{{ r.editadoEm ? ' (corrigido)' : '' }}</span>
                            <span v-if="r.meu || (sessao.gerencia && d.podeEditar)" class="acoes-rel">
                                <button class="link" type="button" @click="registrar({ registro: r })">corrigir</button>
                                <button class="link" type="button" @click="apagarRegistro(r)">apagar</button></span></div>
                        <div v-if="r.motivo" class="motivo-rel">{{ r.motivo }}</div>
                        <div class="descricao-rel">{{ r.descricao }}</div>
                    </li>
                </ul>
                <p v-else class="suave">Nenhum contato registrado ainda.</p>
            </section>
        </div>
        <aside class="lado">
            <section class="cartao">
                <h3>Dados cadastrais</h3>
                <dl class="dados">
                    <div><dt>CNPJ</dt><dd>{{ cnpjFmt(o.documento) || '—' }}</dd></div>
                    <div><dt>Nome fantasia</dt><dd>{{ o.nomeFantasia || '—' }}</dd></div>
                    <div><dt>Segmento</dt><dd>{{ o.segmento || '—' }}</dd></div>
                    <MostrarCampos :defs="defs" :valores="o.extras" />
                    <div><dt>Telefone</dt><dd><a v-if="o.telefone" :href="'tel:' + o.telefone.replace(/[^\d+]/g, '')">{{ o.telefone }}</a><template v-else>—</template></dd></div>
                    <div><dt>E-mail</dt><dd><a v-if="o.email" :href="'mailto:' + o.email">{{ o.email }}</a><template v-else>—</template></dd></div>
                    <div><dt>Site</dt><dd><a v-if="o.site" :href="linkSite(o.site)" target="_blank" rel="noopener noreferrer">{{ o.site }}</a><template v-else>—</template></dd></div>
                    <div><dt>Endereço</dt><dd>{{ [o.endereco, [o.cidade, o.uf].filter(Boolean).join(' - ')].filter(Boolean).join(', ') || '—' }}</dd></div>
                    <div v-if="o.observacoes"><dt>Observações</dt><dd style="white-space:pre-wrap">{{ o.observacoes }}</dd></div>
                    <div><dt>Cadastrado em</dt><dd>{{ dataHora(o.criadoEm) }}</dd></div>
                </dl>
            </section>
            <section class="cartao grupo-empresas">
                <div class="cabecalho" style="margin-bottom:8px"><h3 style="margin:0">Matriz e filiais</h3>
                    <button v-if="d.podeEditar" class="botao secundario mini" type="button" @click="definirMatriz">{{ d.matriz ? 'Trocar matriz' : 'Definir matriz' }}</button></div>
                <p v-if="d.matriz" style="margin:0 0 8px">Filial de <a :href="'#/organizacao/' + d.matriz.id"><strong>{{ d.matriz.nome }}</strong></a></p>
                <template v-if="d.filiais.length">
                    <p class="suave pequeno" style="margin:0 0 6px">{{ d.filiais.length }} filial(is):</p>
                    <ul class="filiais">
                        <li v-for="f in d.filiais" :key="f.id"><a :href="'#/organizacao/' + f.id">{{ f.nome }}</a>
                            <span class="suave pequeno">{{ [f.cidade, f.uf].filter(Boolean).join(' - ') }}</span> <Selo tipo="situacao" :valor="f.situacao" /></li>
                    </ul>
                    <dl v-if="d.grupo" class="dados" style="margin-top:10px">
                        <div><dt>Grupo ({{ d.grupo.empresas }} empresas) · em aberto</dt><dd>{{ d.grupo.abertas }} · {{ reais(d.grupo.valorAberto) }}</dd></div>
                        <div><dt>Grupo · ganho</dt><dd>{{ d.grupo.ganhas }} · {{ reais(d.grupo.valorGanho) }}</dd></div></dl>
                </template>
                <p v-else-if="!d.matriz" class="suave pequeno" style="margin:0">Sem matriz nem filiais. Se esta empresa for filial de outra, defina a matriz.</p>
            </section>
            <section class="cartao" data-anexos><BlocoAnexos :alvo="{ organizacaoId: id }" /></section>
            <section class="cartao">
                <h3>Oportunidades</h3>
                <TabelaOps :ops="d.oportunidades" />
            </section>
            <section class="cartao">
                <h3>Atividades</h3>
                <div class="registrar">
                    <button class="botao secundario mini" type="button" @click="novaAtividade('TAREFA')">+ Tarefa</button>
                    <button class="botao secundario mini" type="button" @click="novaAtividade('REUNIAO')">+ Reunião</button>
                </div>
                <ListaAtividades :atividades="d.atividades" @mudou="recarregar" />
            </section>
        </aside>
    </div>
</template>
