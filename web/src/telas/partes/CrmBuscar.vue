<!-- CRM > Prospecção > Buscar: uma busca só em clientes, leads e contatos (nome, CNPJ, e-mail, telefone).
     Antes de prospectar, confere se já existe e de quem é. (de telas/crm-buscar.js) -->
<script setup>
import { computed, inject, onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { cnpjFmt, data } from '@/util/formato.js';
import { formLead } from '@/util/formularios.js';
import { vFoco } from '@/util/foco.js';
import Selo from '@/componentes/Selo.vue';
import BotoesContato from '@/componentes/BotoesContato.vue';
import { crmEstado } from './crm-estado.js';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const q = ref(crmEstado.ultimaBusca);
/** Resposta de /api/crm/busca: { q, clientes, leads, contatos }. null = nada buscado. */
const r = ref(null);
let relogio, ultimo = 0;
onUnmounted(() => clearTimeout(relogio));

async function buscar() {
    const termo = q.value.trim();
    crmEstado.ultimaBusca = termo;
    const minha = ++ultimo;
    if (termo.length < 2) { r.value = null; return; }
    let achado;
    try { achado = await api.get('/api/crm/busca?q=' + encodeURIComponent(termo)); }
    catch (e) { if (minha === ultimo) aviso(e.message, 'erro'); return; }
    if (minha !== ultimo) return;
    r.value = achado;
}
function digitou() { clearTimeout(relogio); relogio = setTimeout(buscar, 300); }
if (q.value) buscar();

// ---------- sem nada digitado: os clientes da base já aparecem ----------
/** { itens, total, pagina, totalPaginas } de /api/organizacoes (só clientes ativos, em ordem alfabética). */
const base = ref(null);
const carregandoMais = ref(false);
async function carregarBase(pagina = 0) {
    try {
        const p = await api.get('/api/organizacoes?situacao=CLIENTE&pagina=' + pagina);
        base.value = pagina === 0 ? p : { ...p, itens: [...base.value.itens, ...p.itens] };
    } catch (e) { if (pagina > 0) aviso(e.message, 'erro'); }   // a busca continua funcionando sem a lista
}
async function maisClientes() {
    carregandoMais.value = true;
    await carregarBase(base.value.pagina + 1);
    carregandoMais.value = false;
}
carregarBase();

const nada = computed(() => !r.value.clientes.length && !r.value.leads.length && !r.value.contatos.length);
const pareceCnpj = computed(() => r.value.q.replace(/\D/g, '').length === 14);
const junta = (...partes) => partes.filter(Boolean).join(' · ');

/** O que foi buscado já entra preenchido no "Criar lead": CNPJ, telefone ou razão social. */
function criarLead() {
    const termo = r.value.q;
    const so = termo.replace(/\D/g, '');
    crmEstado.prefillLead = so.length === 14 ? { cnpj: so }
        : so.length >= 8 && so.length === termo.replace(/[\s()+-]/g, '').length ? { telefone: termo } : { razaoSocial: termo };
    app.ir('crm/criar-lead');
}
function abrirCliente(ev, c) {
    if (!ev.target.closest('a, button')) app.ir('organizacao/' + c.id);
}
async function abrirLead(l) {
    try {
        const lead = await api.get('/api/leads/' + l.id);
        const res = await formLead(lead);
        if (res?.convertido) app.ir('oportunidade/' + res.convertido.id);
    } catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cartao busca-crm">
        <h1>Buscar</h1>
        <p class="suave">Antes de prospectar, veja se a empresa ou a pessoa já está na base e com quem.</p>
        <input v-model="q" v-foco type="search" data-q class="campo-busca-grande"
               placeholder="Nome da empresa, CNPJ, pessoa, e-mail ou telefone" aria-label="Buscar no CRM" autocomplete="off" @input="digitou">
        <p class="dica">Telefone e CNPJ podem ser digitados com ou sem pontuação.</p>
    </div>
    <div data-resultado>
        <template v-if="r">
            <div v-if="nada" class="cartao vazio">
                <strong>Nada encontrado para "{{ r.q }}"</strong>
                Ninguém da equipe tem esta empresa ou pessoa. Pode prospectar.
                <div style="margin-top:16px"><button class="botao" type="button" @click="criarLead">Criar lead{{ pareceCnpj ? ' com este CNPJ' : ` "${r.q}"` }}</button></div>
            </div>

            <section v-if="r.clientes.length" class="cartao">
                <h2>Clientes <span class="suave pequeno">{{ r.clientes.length }}</span></h2>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Cliente</th><th>Situação</th><th class="opcional">Farol</th><th class="opcional">Responsável</th><th class="opcional">Último contato</th></tr></thead>
                    <tbody>
                        <tr v-for="c in r.clientes" :key="c.id" class="clicavel" @click="abrirCliente($event, c)">
                            <td><a class="forte" :href="'#/organizacao/' + c.id">{{ c.nome }}</a>
                                <div class="suave pequeno">{{ junta(c.nomeFantasia, cnpjFmt(c.documento), c.telefone) }}</div></td>
                            <td><Selo tipo="situacao" :valor="c.situacao" /></td>
                            <td class="opcional"><Selo tipo="farol" :valor="c.farol" /></td>
                            <td class="opcional"><template v-if="c.responsavel?.nome">{{ c.responsavel.nome }}</template><span v-else class="suave">sem responsável</span></td>
                            <td class="opcional"><template v-if="c.ultimoContato">{{ data(c.ultimoContato) }}</template><span v-else class="suave">nunca</span></td>
                        </tr>
                    </tbody>
                </table></div>
            </section>

            <section v-if="r.leads.length && sessao.moduloLigado('leads')" class="cartao">
                <h2>Leads <span class="suave pequeno">{{ r.leads.length }}</span></h2>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Razão social</th><th>Status</th><th>Responsável</th><th></th></tr></thead>
                    <tbody>
                        <tr v-for="l in r.leads" :key="l.id">
                            <td><strong>{{ l.razaoSocial }}</strong>
                                <div class="suave pequeno">{{ junta(cnpjFmt(l.cnpj), l.contatoNome, l.telefone) }}</div></td>
                            <td><Selo tipo="lead" :valor="l.status" /></td>
                            <td><template v-if="l.responsavel">{{ l.responsavel.nome }}</template><span v-else class="suave">sem responsável</span></td>
                            <td><button v-if="l.podeAbrir" class="botao secundario mini" type="button" @click="abrirLead(l)">Abrir</button>
                                <span v-else class="suave pequeno">{{ l.responsavel ? 'Lead de ' + l.responsavel.nome : 'Na fila da gestão' }}</span></td>
                        </tr>
                    </tbody>
                </table></div>
            </section>

            <section v-if="r.contatos.length" class="cartao">
                <h2>Contatos <span class="suave pequeno">{{ r.contatos.length }}</span></h2>
                <ul class="atividades">
                    <li v-for="c in r.contatos" :key="c.id" class="atividade"><div class="corpo">
                        <a class="forte" :href="'#/contato/' + c.id" style="font-weight:600">{{ c.nome }}</a>
                        <span v-if="c.organizacao" class="suave"> · <a :href="'#/organizacao/' + c.organizacao.id">{{ c.organizacao.nome }}</a></span>
                        <div v-if="c.cargo || c.departamento" class="suave pequeno">{{ junta(c.cargo, c.departamento) }}</div>
                        <div class="acoes-contato"><BotoesContato :contato="c" /></div>
                    </div></li>
                </ul>
            </section>
        </template>

        <!-- Nada digitado ainda: a lista dos clientes da base, para já ver quem é de quem sem precisar buscar. -->
        <section v-else-if="base && base.itens.length" class="cartao" data-clientes-base>
            <h2>Clientes da base <span class="suave pequeno">{{ base.total }}</span></h2>
            <p class="suave pequeno" style="margin-top:-6px">Clientes ativos em ordem alfabética. Digite acima para achar também leads e contatos.</p>
            <div class="tabela-rolagem"><table>
                <thead><tr><th>Cliente</th><th>Situação</th><th class="opcional">Farol</th><th class="opcional">Responsável</th><th class="opcional">Último contato</th></tr></thead>
                <tbody>
                    <tr v-for="c in base.itens" :key="c.id" class="clicavel" @click="abrirCliente($event, c)">
                        <td><a class="forte" :href="'#/organizacao/' + c.id">{{ c.nome }}</a>
                            <div class="suave pequeno">{{ junta(c.nomeFantasia, cnpjFmt(c.documento), c.telefone) }}</div></td>
                        <td><Selo tipo="situacao" :valor="c.situacao" /></td>
                        <td class="opcional"><Selo tipo="farol" :valor="c.farol" /></td>
                        <td class="opcional"><template v-if="c.responsavel?.nome">{{ c.responsavel.nome }}</template><span v-else class="suave">sem responsável</span></td>
                        <td class="opcional"><template v-if="c.ultimoContato">{{ data(c.ultimoContato) }}</template><span v-else class="suave">nunca</span></td>
                    </tr>
                </tbody>
            </table></div>
            <div v-if="base.pagina + 1 < base.totalPaginas" style="margin-top:12px; text-align:center">
                <button class="botao secundario" type="button" :disabled="carregandoMais" @click="maisClientes">
                    {{ carregandoMais ? 'Carregando…' : `Mostrar mais (${base.itens.length} de ${base.total})` }}</button>
            </div>
        </section>
    </div>
</template>
