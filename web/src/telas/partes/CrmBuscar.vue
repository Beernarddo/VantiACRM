<!-- CRM > Prospecção > Buscar: uma busca só em clientes, leads e contatos (nome, CNPJ, e-mail, telefone).
     Antes de prospectar, confere se já existe e de quem é. (de telas/crm-buscar.js) -->
<script setup>
import { computed, inject, onUnmounted, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { cnpjFmt, data, SITUACAO } from '@/util/formato.js';
import { equipe } from '@/util/dados.js';
import { formLead, formOrganizacao } from '@/util/formularios.js';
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
    if (termo.length >= 3) lembrar(termo);
}

// ---------- buscas recentes (só neste navegador) ----------
const CHAVE_RECENTES = 'vantia.buscasRecentes';
const recentes = ref((() => { try { return JSON.parse(localStorage.getItem(CHAVE_RECENTES)) || []; } catch { return []; } })());
function lembrar(termo) {
    recentes.value = [termo, ...recentes.value.filter(t => t.toLowerCase() !== termo.toLowerCase())].slice(0, 6);
    try { localStorage.setItem(CHAVE_RECENTES, JSON.stringify(recentes.value)); } catch { /* sem espaço: tudo bem */ }
}
function esquecerRecentes() { recentes.value = []; try { localStorage.removeItem(CHAVE_RECENTES); } catch { /* idem */ } }
function usar(termo) { q.value = termo; clearTimeout(relogio); buscar(); }

// ---------- números da base (os cartões do topo também filtram a lista) ----------
const resumo = ref(null);
const resumoLeads = ref(null);
api.get('/api/organizacoes/resumo').then(x => { resumo.value = x; }).catch(() => {});
if (sessao.moduloLigado('leads')) api.get('/api/leads/resumo').then(x => { resumoLeads.value = x; }).catch(() => {});
const n = v => (v ?? 0).toLocaleString('pt-BR');
function atalho(filtro) {
    Object.assign(fil, { situacao: 'CLIENTE', farol: '', resp: '', contato: '' }, filtro);
    q.value = ''; r.value = null; crmEstado.ultimaBusca = '';
    filtrou();
}
const atalhoAtivo = filtro => Object.entries({ situacao: 'CLIENTE', farol: '', resp: '', contato: '', ...filtro }).every(([k, v]) => fil[k] === v) && !r.value;
async function novoCliente() {
    const o = await formOrganizacao();
    if (o) app.ir('organizacao/' + o.id);
}
function digitou() { clearTimeout(relogio); relogio = setTimeout(buscar, 300); }
if (q.value) buscar();

// ---------- filtros da tabela de clientes (Situação, Farol, Responsável, Último contato) ----------
const FAROIS = ['Verde', 'Amarelo', 'Vermelho'];
const fil = reactive(crmEstado.filtros);
const time = ref([]);
equipe().then(p => { time.value = p; }).catch(() => {});
const comFiltros = computed(() => fil.situacao !== 'CLIENTE' || fil.farol || fil.resp || fil.contato);
function limparFiltros() { Object.assign(fil, { situacao: 'CLIENTE', farol: '', resp: '', contato: '' }); filtrou(); }
function filtrou() { carregarBase(); }

/** Os clientes achados pela busca passam pelos mesmos filtros (aqui mesmo: a busca traz no máximo 10). */
function passa(c) {
    if (fil.situacao && c.situacao !== fil.situacao) return false;
    if (fil.farol === 'SEM' ? !!c.farol : fil.farol && c.farol !== fil.farol) return false;
    if (fil.resp === 'SEM' ? !!c.responsavel?.id : fil.resp && String(c.responsavel?.id) !== fil.resp) return false;
    if (fil.contato === 'NUNCA' && c.ultimoContato) return false;
    if (fil.contato === 'SEM30' && c.ultimoContato && new Date(c.ultimoContato + 'T00:00') >= new Date(Date.now() - 30 * 864e5)) return false;
    if (fil.contato === 'ATRASADO' && !c.foraDaPeriodicidade) return false;
    return true;
}
const clientesAchados = computed(() => r.value ? r.value.clientes.filter(passa) : []);

// ---------- sem nada digitado: os clientes da base já aparecem ----------
/** { itens, total, pagina, totalPaginas } de /api/organizacoes (em ordem alfabética, com os filtros acima). */
const base = ref(null);
const carregandoMais = ref(false);
let ultimaBase = 0;
async function carregarBase(pagina = 0) {
    const minha = ++ultimaBase;
    const p = new URLSearchParams({ pagina });
    if (fil.situacao) p.set('situacao', fil.situacao);
    if (fil.farol) p.set('farol', fil.farol);
    if (fil.resp === 'SEM') p.set('semResponsavel', 'true');
    else if (fil.resp) p.set('responsavelId', fil.resp);
    if (fil.contato === 'SEM30') p.set('semContato30', 'true');
    if (fil.contato === 'NUNCA') p.set('nuncaContatado', 'true');
    if (fil.contato === 'ATRASADO') p.set('foraDaPeriodicidade', 'true');
    try {
        const res = await api.get('/api/organizacoes?' + p);
        if (minha !== ultimaBase) return;   // chegou um filtro mais novo
        base.value = pagina === 0 ? res : { ...res, itens: [...base.value.itens, ...res.itens] };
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
    <div class="cartao busca-crm busca-topo">
        <div class="busca-topo-cabeca">
            <div><h1>Buscar</h1>
                <p class="suave">Antes de prospectar, veja se a empresa ou a pessoa já está na base e com quem.</p></div>
            <div class="acoes-rapidas">
                <a v-if="sessao.moduloLigado('leads')" class="botao secundario" href="#/crm/criar-lead" title="Cadastra um novo lead para prospectar.">+ Lead</a>
                <a class="botao secundario" href="#/crm/criar-oportunidade" title="Abre uma nova negociação de venda.">+ Oportunidade</a>
                <button class="botao" type="button" title="Cadastra uma nova empresa." @click="novoCliente">+ Cliente</button>
            </div>
        </div>
        <div class="campo-busca-icone">
            <span class="lupa" aria-hidden="true">⌕</span>
            <input v-model="q" v-foco type="search" data-q class="campo-busca-grande"
                   placeholder="Nome da empresa, CNPJ, pessoa, e-mail ou telefone" aria-label="Buscar no CRM" autocomplete="off" @input="digitou">
        </div>
        <div class="busca-rodape">
            <span class="dica" style="margin:0">Telefone e CNPJ podem ser digitados com ou sem pontuação.</span>
            <span v-if="recentes.length" class="recentes" aria-label="Buscas recentes">
                <span class="suave pequeno">Recentes:</span>
                <button v-for="t in recentes" :key="t" type="button" class="chip mini" :title="'Buscar de novo: ' + t" @click="usar(t)">{{ t }}</button>
                <button type="button" class="link-suave pequeno" title="Apaga a lista de buscas recentes deste navegador." @click="esquecerRecentes">limpar</button>
            </span>
        </div>
    </div>

    <div v-if="resumo" class="indicadores cinco" data-resumo-base>
        <button type="button" class="cartao indicador indicador-botao" :class="{ ativo: atalhoAtivo({}) }" title="Clientes com contrato ativo. Clique para listar." @click="atalho({})">
            <div class="rotulo-ind">Clientes ativos</div><div class="valor">{{ n(resumo.porSituacao.CLIENTE) }}</div>
            <div class="detalhe">{{ n(resumo.total) }} empresas na base</div></button>
        <button type="button" class="cartao indicador indicador-botao" :class="{ ativo: atalhoAtivo({ situacao: 'PROSPECT' }) }" title="Empresas que ainda não compraram. Clique para listar." @click="atalho({ situacao: 'PROSPECT' })">
            <div class="rotulo-ind">Prospects</div><div class="valor">{{ n(resumo.porSituacao.PROSPECT) }}</div>
            <div class="detalhe">{{ n(resumo.porSituacao.INATIVO) }} inativos</div></button>
        <button type="button" class="cartao indicador indicador-botao" :class="{ ativo: atalhoAtivo({ farol: 'Vermelho', situacao: '' }) }" title="Clientes com farol vermelho: risco de perder. Clique para listar." @click="atalho({ farol: 'Vermelho', situacao: '' })">
            <div class="rotulo-ind">Farol vermelho</div><div class="valor alerta-valor">{{ n(resumo.porFarol.Vermelho) }}</div>
            <div class="detalhe">{{ n(resumo.porFarol.Amarelo) }} no amarelo</div></button>
        <button type="button" class="cartao indicador indicador-botao" :class="{ ativo: atalhoAtivo({ contato: 'SEM30', situacao: '' }) }" title="Empresas sem relacionamento registrado há mais de 30 dias (ou nunca). Clique para listar." @click="atalho({ contato: 'SEM30', situacao: '' })">
            <div class="rotulo-ind">Sem contato +30d</div><div class="valor">{{ n(resumo.semContato30) }}</div>
            <div class="detalhe">precisam de um alô</div></button>
        <a v-if="resumoLeads" class="cartao indicador indicador-botao" href="#/visao-geral/leads" title="Leads ainda não trabalhados. Clique para abrir a lista de leads.">
            <div class="rotulo-ind">Leads novos</div><div class="valor">{{ n(resumoLeads.novos) }}</div>
            <div class="detalhe">{{ n(resumoLeads.emContato) }} em contato<template v-if="resumoLeads.semResponsavel"> · {{ n(resumoLeads.semResponsavel) }} na fila</template></div></a>
        <button v-else type="button" class="cartao indicador indicador-botao" :class="{ ativo: atalhoAtivo({ farol: 'SEM' }) }" title="Clientes que ainda não têm farol. Clique para listar." @click="atalho({ farol: 'SEM' })">
            <div class="rotulo-ind">Sem farol</div><div class="valor">{{ n(resumo.porFarol.SEM) }}</div>
            <div class="detalhe">ainda sem classificação</div></button>
    </div>
    <div class="barra-filtros" data-filtros-clientes role="group" aria-label="Filtros da lista de clientes">
        <label class="filtro-inline"><span class="suave pequeno">Situação</span>
            <select v-model="fil.situacao" data-f-situacao @change="filtrou"><option value="">Todas</option>
                <option v-for="(n, k) in SITUACAO" :key="k" :value="k">{{ n }}</option></select></label>
        <label class="filtro-inline"><span class="suave pequeno">Farol</span>
            <select v-model="fil.farol" data-f-farol @change="filtrou"><option value="">Todos</option>
                <option v-for="x in FAROIS" :key="x" :value="x">{{ x }}</option><option value="SEM">Sem farol</option></select></label>
        <label class="filtro-inline"><span class="suave pequeno">Responsável</span>
            <select v-model="fil.resp" data-f-resp @change="filtrou"><option value="">Todos</option><option value="SEM">Sem responsável</option>
                <option v-for="u in time" :key="u.id" :value="String(u.id)">{{ u.nome }}</option></select></label>
        <label class="filtro-inline"><span class="suave pequeno">Último contato</span>
            <select v-model="fil.contato" data-f-contato @change="filtrou"><option value="">Qualquer</option>
                <option value="SEM30">Sem contato há +30 dias</option><option value="ATRASADO">Fora da periodicidade</option>
                <option value="NUNCA">Nunca contatado</option></select></label>
        <button v-if="comFiltros" class="botao secundario mini" type="button" @click="limparFiltros">Limpar filtros</button>
    </div>
    <div data-resultado>
        <template v-if="r">
            <div v-if="nada" class="cartao vazio">
                <strong>Nada encontrado para "{{ r.q }}"</strong>
                Ninguém da equipe tem esta empresa ou pessoa. Pode prospectar.
                <div style="margin-top:16px"><button class="botao" type="button" @click="criarLead">Criar lead{{ pareceCnpj ? ' com este CNPJ' : ` "${r.q}"` }}</button></div>
            </div>

            <section v-if="r.clientes.length" class="cartao">
                <h2>Clientes <span class="suave pequeno">{{ clientesAchados.length }}<template v-if="clientesAchados.length !== r.clientes.length"> de {{ r.clientes.length }} (filtrados)</template></span></h2>
                <p v-if="!clientesAchados.length" class="suave pequeno">Nenhum dos clientes achados passa pelos filtros. <a href="" @click.prevent="limparFiltros">Limpar filtros</a></p>
                <div class="tabela-rolagem"><table>
                    <thead><tr><th>Cliente</th><th>Situação</th><th class="opcional">Farol</th><th class="opcional">Responsável</th><th class="opcional">Último contato</th></tr></thead>
                    <tbody>
                        <tr v-for="c in clientesAchados" :key="c.id" class="clicavel" @click="abrirCliente($event, c)">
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
        <section v-else-if="base" class="cartao" data-clientes-base>
            <h2>{{ comFiltros ? 'Clientes com esses filtros' : 'Clientes da base' }} <span class="suave pequeno">{{ base.total }}</span></h2>
            <p class="suave pequeno" style="margin-top:-6px">Em ordem alfabética. Digite acima para achar também leads e contatos.</p>
            <div v-if="!base.itens.length" class="vazio"><strong>Nenhum cliente com esses filtros</strong>
                <button class="botao secundario mini" type="button" @click="limparFiltros">Limpar filtros</button></div>
            <div v-else class="tabela-rolagem"><table>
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
