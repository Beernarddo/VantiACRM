<!-- BI (#/bi e #/bi/{id da análise}): a pessoa cruza os dados do CRM como numa tabela dinâmica.
     Monta em frases (1 Dados de · 2 Medir · 3 Agrupar por / Comparar por · 4 Filtrar) com menus "＋", ou num atalho pronto; vê em tabela, barras,
     linhas, pizza ou número, salva, manda para o chat da equipe e baixa em Excel ou PDF (imprimir).
     Os números são sempre os de quem está olhando (vendedor = os dele; gestor = a equipe; administrador = tudo). -->
<script setup>
import { computed, inject, nextTick, onUnmounted, reactive, ref, watch } from 'vue';
import { api, sessao as tokens } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import { reais, reaisCurto } from '@/util/formato.js';
import AbasRelatorio from './partes/AbasRelatorio.vue';
import BiGrafico from './partes/BiGrafico.vue';
import BiCompartilhar from './partes/BiCompartilhar.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const SEM_VALOR = '(sem valor)';
const VIZ = [['tabela', 'Tabela'], ['barras', 'Barras'], ['linhas', 'Linhas'], ['pizza', 'Pizza'], ['numero', 'Número']];
const GRAOS = [['dia', 'por dia'], ['mes', 'por mês'], ['trimestre', 'por trimestre'], ['ano', 'por ano']];
const AGG_NUM = [['soma', 'Soma'], ['media', 'Média'], ['min', 'Menor'], ['max', 'Maior'], ['contagem', 'Quantidade']];
const AGG_TXT = [['contagem', 'Quantidade'], ['distintos', 'Distintos']];
const LIMITE = { linhas: 3, colunas: 2, valores: 6, filtros: 12 };
const NOME_POCO = { linhas: 'Linhas', colunas: 'Colunas', valores: 'Valores', filtros: 'Filtros' };

const fontes = await api.get('/api/bi/fontes');
const salvas = ref(await api.get('/api/bi/analises'));

const novaCfg = fonte => ({ fonte, linhas: [], colunas: [], valores: [{ campo: '*', agg: 'contagem' }], filtros: [], viz: 'tabela', ordem: 'nome', medida: 0 });
const cfg = reactive(novaCfg(fontes[0]?.chave));
const atual = ref(null);       // análise salva aberta: { id, nome, minha, compartilhada, autor }
const nome = ref('');
const erroAbrir = ref('');

function aplicar(c) {
    const f = fontes.some(x => x.chave === c?.fonte) ? c.fonte : fontes[0]?.chave;
    Object.assign(cfg, novaCfg(f), c || {}, { fonte: f });
}
if (props.params[0]) {
    try {
        const a = await api.get('/api/bi/analises/' + Number(props.params[0]));
        atual.value = a; nome.value = a.nome; aplicar(a.config);
    } catch (e) { erroAbrir.value = e.status === 404 ? 'Esta análise não existe mais ou não foi compartilhada com você.' : e.message; }
}

const fonte = computed(() => fontes.find(f => f.chave === cfg.fonte));
const campoDe = chave => fonte.value?.campos.find(c => c.chave === String(chave).split('@')[0]);
const dimensoes = computed(() => (fonte.value?.campos || []).filter(c => c.tipo !== 'numero'));
const numeros = computed(() => (fonte.value?.campos || []).filter(c => c.tipo === 'numero'));

function trocarFonte() {
    Object.assign(cfg, novaCfg(cfg.fonte), { viz: cfg.viz });
}

// ---------- montar: clicar ou arrastar um campo para um poço ----------
function por(poco, chave) {
    const c = campoDe(chave);
    if (!c) return;
    if (cfg[poco].length >= LIMITE[poco]) return aviso(`Use até ${LIMITE[poco]} campos em ${NOME_POCO[poco]}.`, 'erro');
    if (poco === 'linhas' || poco === 'colunas') {
        if (c.tipo === 'numero') return aviso(`“${c.nome}” é um número: use em Valores ou em Filtros.`, 'erro');
        if ([...cfg.linhas, ...cfg.colunas].some(k => k.split('@')[0] === c.chave)) return aviso(`“${c.nome}” já está em linhas ou colunas.`, 'erro');
        cfg[poco].push(c.tipo === 'data' ? c.chave + '@mes' : c.chave);
    } else if (poco === 'valores') {
        const agg = c.tipo === 'numero' ? 'soma' : 'distintos';
        if (cfg.valores.some(v => v.campo === c.chave && v.agg === agg)) return;
        cfg.valores.push({ campo: c.chave, agg });
    } else {
        if (cfg.filtros.some(f => f.campo === c.chave)) return;
        cfg.filtros.push({ campo: c.chave, valores: [], de: null, ate: null, min: null, max: null });
        if (c.tipo === 'texto') carregarValores(c.chave);
    }
}
const tirar = (poco, i) => cfg[poco].splice(i, 1);
const trocarGrao = (poco, i, g) => { cfg[poco][i] = cfg[poco][i].split('@')[0] + '@' + g; };
/** Os menus "＋": põe o campo escolhido e volta o menu para o texto inicial. */
function adicionar(poco, ev) {
    const v = ev.target.value;
    ev.target.value = '';
    if (!v) return;
    if (v === '*') { cfg.valores.unshift({ campo: '*', agg: 'contagem' }); return; }
    por(poco, v);
    if (poco === 'filtros') nextTick(() => document.querySelector(`[data-bi-filtro="${CSS.escape(v)}"]`)?.setAttribute('open', ''));
}
/** Campos que ainda podem agrupar (não são número e não estão em linhas nem colunas). */
const livres = computed(() => dimensoes.value.filter(c => ![...cfg.linhas, ...cfg.colunas].some(k => k.split('@')[0] === c.chave)));
/** Atalhos montados a partir dos campos da fonte: um clique e já sai o gráfico. */
const atalhos = computed(() => {
    const f = fonte.value;
    if (!f) return [];
    const lista = [{ nome: 'Total geral', dica: 'Só os números, sem agrupar', linhas: [], viz: 'numero' }];
    const datas = f.campos.filter(c => c.tipo === 'data');
    datas.slice(0, 2).forEach(c => lista.push({ nome: 'Por mês (' + c.nome.toLowerCase() + ')', dica: 'Evolução mês a mês pela ' + c.nome.toLowerCase(), linhas: [c.chave + '@mes'], viz: 'linhas', ordem: 'nome' }));
    f.campos.filter(c => c.tipo === 'texto').slice(0, 5).forEach(c => lista.push({ nome: 'Por ' + c.nome.toLowerCase(), dica: 'Ranking por ' + c.nome.toLowerCase(), linhas: [c.chave], viz: 'barras', ordem: 'valor' }));
    return lista;
});
function usarAtalho(a) {
    Object.assign(cfg, { linhas: [...a.linhas], colunas: [], viz: a.viz, ordem: a.ordem || cfg.ordem });
}
const PERIODOS = [['mes', 'Este mês'], ['mesPassado', 'Mês passado'], ['90', 'Últimos 90 dias'], ['ano', 'Este ano']];
function periodo(f, p) {
    const h = new Date(), iso = d => d.toLocaleDateString('sv-SE');
    const y = h.getFullYear(), m = h.getMonth();
    const [de, ate] = p === 'mes' ? [new Date(y, m, 1), new Date(y, m + 1, 0)] : p === 'mesPassado' ? [new Date(y, m - 1, 1), new Date(y, m, 0)]
        : p === 'ano' ? [new Date(y, 0, 1), new Date(y, 11, 31)] : [new Date(h - 90 * 86400000), h];
    f.de = iso(de); f.ate = iso(ate);
}
function fecharFiltros(e) { document.querySelectorAll('.bi-filtro[open]').forEach(d => { if (!d.contains(e.target)) d.removeAttribute('open'); }); }
document.addEventListener('click', fecharFiltros);
onUnmounted(() => document.removeEventListener('click', fecharFiltros));
const pegar = (ev, chave) => { ev.dataTransfer.setData('text/plain', chave); ev.dataTransfer.effectAllowed = 'copy'; };
const sobre = ref('');
function soltar(ev, poco) { sobre.value = ''; por(poco, ev.dataTransfer.getData('text/plain')); }

const listas = reactive({});   // valores possíveis de cada campo de texto filtrado
async function carregarValores(chave) {
    const k = cfg.fonte + '/' + chave;
    if (listas[k]) return;
    try { listas[k] = await api.get(`/api/bi/valores?fonte=${encodeURIComponent(cfg.fonte)}&campo=${encodeURIComponent(chave)}`); }
    catch (e) { aviso(e.message, 'erro'); }
}
cfg.filtros.forEach(f => campoDe(f.campo)?.tipo === 'texto' && carregarValores(f.campo));
const resumoFiltro = f => {
    const c = campoDe(f.campo);
    if (c.tipo === 'texto') return f.valores.length ? f.valores.length + (f.valores.length === 1 ? ' escolhido' : ' escolhidos') : 'todos';
    const a = c.tipo === 'data' ? [f.de, f.ate] : [f.min, f.max];
    return a.some(v => v != null && v !== '') ? 'faixa' : 'todos';
};

// ---------- consulta ----------
const pedido = () => ({
    fonte: cfg.fonte, linhas: cfg.linhas, colunas: cfg.colunas, valores: cfg.valores,
    filtros: cfg.filtros.map(f => ({ campo: f.campo, valores: f.valores, de: f.de || null, ate: f.ate || null,
        min: f.min === '' || f.min == null ? null : Number(f.min), max: f.max === '' || f.max == null ? null : Number(f.max) })),
});
const r = ref(null);
const erro = ref('');
const carregando = ref(false);
let vez = 0, relogio = null;
async function consultar() {
    if (!cfg.fonte) return;
    const minha = ++vez;
    carregando.value = true;
    try {
        const novo = await api.post('/api/bi/consultar', pedido());
        if (minha === vez) { r.value = novo; erro.value = ''; if (cfg.medida >= novo.medidas.length) cfg.medida = 0; }
    } catch (e) { if (minha === vez) erro.value = e.message; }
    finally { if (minha === vez) carregando.value = false; }
}
watch(() => JSON.stringify(pedido()), () => { clearTimeout(relogio); relogio = setTimeout(consultar, 250); });
await consultar();

// ---------- como mostrar ----------
const fmtNum = v => (v == null ? '—' : Number(v).toLocaleString('pt-BR', { maximumFractionDigits: 2 }));
const fmtCurtoNum = v => (v == null ? '—' : Math.abs(v) >= 1000 ? Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 }).format(v) : fmtNum(v));
const fmtMed = (m, v) => (v == null ? '—' : m.formato === 'moeda' ? reais(v) : fmtNum(v));
function fmtDim(d, v) {
    if (v == null) return SEM_VALOR;
    if (d.rotulos?.[v]) return d.rotulos[v];
    if (d.tipo === 'data') {
        const g = d.chave.split('@')[1];
        if (g === 'mes') return v.slice(5, 7) + '/' + v.slice(0, 4);
        if (g === 'dia') return v.slice(8, 10) + '/' + v.slice(5, 7) + '/' + v.slice(0, 4);
        if (g === 'trimestre') return v.slice(6) + 'º tri/' + v.slice(0, 4);
    }
    return v;
}
const chaveDe = partes => JSON.stringify(partes);

/** O resultado arrumado para a tabela e para o gráfico. */
const visao = computed(() => {
    const x = r.value;
    if (!x) return null;
    const nl = x.nLinhas, nc = x.nColunas, dims = x.dimensoes, meds = x.medidas, m = Math.min(cfg.medida, meds.length - 1);
    const rotLin = k => k.map((v, i) => fmtDim(dims[i], v));
    const rotCol = k => k.map((v, i) => fmtDim(dims[nl + i], v)).join(' · ');
    let linhas;      // [{ chave: [..], rotulos: [..], celulas: { chaveCol: [m..] }, total: [m..] }]
    let colunas = []; // [{ chave, rotulo, total: [m..] }]
    if (nc) {
        colunas = x.totaisColunas.map(t => ({ chave: chaveDe(t.slice(0, nc)), rotulo: rotCol(t.slice(0, nc)), total: t.slice(nc) }));
        const mapa = new Map();
        const base = nl ? x.totaisLinhas.map(t => ({ k: t.slice(0, nl), total: t.slice(nl) })) : [{ k: [], total: x.geral }];
        base.forEach(b => mapa.set(chaveDe(b.k), { chave: b.k, rotulos: rotLin(b.k), celulas: {}, total: b.total }));
        x.linhas.forEach(l => { const alvo = mapa.get(chaveDe(l.slice(0, nl))); if (alvo) alvo.celulas[chaveDe(l.slice(nl, nl + nc))] = l.slice(nl + nc); });
        linhas = [...mapa.values()];
    } else {
        linhas = nl ? x.linhas.map(l => ({ chave: l.slice(0, nl), rotulos: rotLin(l.slice(0, nl)), celulas: {}, total: l.slice(nl) })) : [];
    }
    if (cfg.ordem === 'valor') linhas = [...linhas].sort((a, b) => (b.total[m] ?? -Infinity) - (a.total[m] ?? -Infinity));
    return { nl, nc, dims, meds, m, linhas, colunas, geral: x.geral };
});

const grafico = computed(() => {
    const v = visao.value;
    if (!v || !['barras', 'linhas', 'pizza'].includes(cfg.viz) || (!v.nl && !v.nc)) return null;
    const med = v.meds[v.m], pizza = cfg.viz === 'pizza';
    const max = pizza ? 7 : cfg.viz === 'barras' ? 30 : 60;
    let categorias, series, total, nota = '';
    if (v.nl) {
        total = v.linhas.length;
        let itens = v.linhas;
        if (pizza) itens = [...itens].sort((a, b) => (b.total[v.m] ?? 0) - (a.total[v.m] ?? 0));
        const usadas = itens.slice(0, max);
        categorias = usadas.map(l => l.rotulos.join(' · '));
        if (v.nc && !pizza) {
            const cols = [...v.colunas].sort((a, b) => (b.total[v.m] ?? 0) - (a.total[v.m] ?? 0)).slice(0, 8);
            series = cols.map(c => ({ nome: c.rotulo, valores: usadas.map(l => l.celulas[c.chave]?.[v.m] ?? null) }));
            if (v.colunas.length > 8) nota = `Mostrando as 8 maiores séries de ${v.colunas.length}. `;
        } else {
            series = [{ nome: med.nome, valores: usadas.map(l => l.total[v.m]) }];
            if (pizza && itens.length > max) {
                categorias.push('Outros');
                series[0].valores.push(itens.slice(max).reduce((s, l) => s + (Number(l.total[v.m]) || 0), 0));
            }
        }
    } else {
        total = v.colunas.length;
        const usadas = (pizza ? [...v.colunas].sort((a, b) => (b.total[v.m] ?? 0) - (a.total[v.m] ?? 0)) : v.colunas).slice(0, max);
        categorias = usadas.map(c => c.rotulo);
        series = [{ nome: med.nome, valores: usadas.map(c => c.total[v.m]) }];
    }
    if (!pizza && total > max) nota += `Mostrando ${max} de ${total} ${cfg.ordem === 'valor' ? '(os maiores)' : '(ordene por maior valor para ver os principais)'}. A tabela abaixo tem todos.`;
    if (pizza && v.nc && v.nl) nota += 'A pizza usa o total de cada linha.';
    return { categorias, series, nota, fmt: x => fmtMed(med, x), fmtCurto: med.formato === 'moeda' ? reaisCurto : fmtCurtoNum, titulo: med.nome };
});

// ---------- salvar, abrir, excluir ----------
const cfgSalvar = () => JSON.parse(JSON.stringify(cfg));
const podeAlterar = computed(() => !atual.value || atual.value.minha || sessao.admin);
async function salvar(como) {
    const n = nome.value.trim();
    if (!n) return aviso('Dê um nome para a análise antes de salvar.', 'erro');
    try {
        const nova = como || !atual.value || !podeAlterar.value;
        const a = nova ? await api.post('/api/bi/analises', { nome: n, config: cfgSalvar() })
            : await api.put('/api/bi/analises/' + atual.value.id, { nome: n, config: cfgSalvar() });
        aviso('Análise salva.');
        if (nova) return app.ir('bi/' + a.id);
        atual.value = a;
        salvas.value = await api.get('/api/bi/analises');
        return a;
    } catch (e) { aviso(e.message, 'erro'); return null; }
}
async function excluir() {
    if (!await confirmar('Excluir “' + atual.value.nome + '”?', 'Quem recebeu esta análise no chat não consegue mais abrir.', 'Excluir', true)) return;
    try { await api.del('/api/bi/analises/' + atual.value.id); aviso('Análise excluída.'); app.ir('bi'); }
    catch (e) { aviso(e.message, 'erro'); }
}
const abrir = id => app.ir(id ? 'bi/' + id : 'bi');
async function compartilhar() {
    if (!atual.value) return aviso('Salve a análise antes de compartilhar.', 'erro');
    if (!atual.value.minha && !sessao.admin) return aviso('Use “Salvar como” para ter a sua cópia e compartilhar.', 'erro');
    if (!await salvar(false)) return;
    abrirModal(BiCompartilhar, { id: atual.value.id, nome: atual.value.nome });
}

// ---------- baixar ----------
const baixando = ref(false);
async function excel() {
    baixando.value = true;
    try {
        const resp = await fetch('/api/bi/excel', {
            method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + tokens.token() },
            body: JSON.stringify({ ...pedido(), nome: nome.value.trim() || 'Análise de ' + fonte.value.nome }),
        });
        if (!resp.ok) throw new Error((await resp.json().catch(() => null))?.erro || 'Não foi possível gerar o Excel.');
        const a = document.createElement('a');
        a.href = URL.createObjectURL(await resp.blob());
        a.download = (nome.value.trim() || 'analise') + '.xlsx';
        document.body.appendChild(a); a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) { aviso(e.message, 'erro'); }
    finally { baixando.value = false; }
}
const pdf = () => window.print();
const hoje = new Date().toLocaleDateString('pt-BR');
</script>

<template>
    <div class="cabecalho nao-imprimir">
        <div><h1>{{ sessao.gerencia ? 'Relatórios' : 'BI' }}</h1><p class="suave">Monte a sua análise: escolha os dados e cruze os campos como quiser</p></div>
    </div>
    <AbasRelatorio v-if="sessao.gerencia && sessao.temModulo('relatorios')" class="nao-imprimir" aba="bi" />
    <div v-if="erroAbrir" class="bi-alerta erro nao-imprimir" role="alert">{{ erroAbrir }}</div>

    <div class="bi-barra nao-imprimir">
        <label class="bi-abrir"><span class="suave pequeno">Análise</span>
            <select data-bi-abrir :value="atual?.id || ''" @change="abrir($event.target.value)">
                <option value="">＋ Nova análise</option>
                <optgroup v-if="salvas.some(a => a.minha)" label="Minhas">
                    <option v-for="a in salvas.filter(a => a.minha)" :key="a.id" :value="a.id">{{ a.nome }}</option></optgroup>
                <optgroup v-if="salvas.some(a => !a.minha)" label="Compartilhadas comigo">
                    <option v-for="a in salvas.filter(a => !a.minha)" :key="a.id" :value="a.id">{{ a.nome }} · de {{ a.autor || 'outra pessoa' }}</option></optgroup>
            </select></label>
        <input v-model="nome" data-bi-nome maxlength="120" placeholder="Dê um nome para salvar" aria-label="Nome da análise" class="bi-nome-campo">
        <button class="botao mini" type="button" data-bi-salvar @click="salvar(false)">{{ atual && podeAlterar ? 'Salvar' : 'Salvar análise' }}</button>
        <button v-if="atual" class="botao secundario mini" type="button" data-bi-salvar-como @click="salvar(true)">Salvar cópia</button>
        <button v-if="atual && podeAlterar" class="botao secundario mini" type="button" data-bi-excluir @click="excluir">Excluir</button>
        <span class="bi-espaco"></span>
        <button v-if="sessao.temModulo('chat')" class="botao secundario mini" type="button" data-bi-compartilhar @click="compartilhar">Compartilhar no chat</button>
        <button class="botao secundario mini" type="button" data-bi-excel :disabled="baixando" @click="excel">{{ baixando ? 'Gerando…' : 'Excel' }}</button>
        <button class="botao secundario mini" type="button" data-bi-pdf @click="pdf">PDF</button>
    </div>

    <div class="bi">
        <div class="cartao bi-montar nao-imprimir">
            <!-- 1. de onde vêm os dados + atalhos prontos -->
            <div class="bi-passo">
                <span class="bi-rotulo"><b>1</b> Dados de</span>
                <div class="bi-fontes" role="radiogroup" aria-label="Dados">
                    <button v-for="f in fontes" :key="f.chave" type="button" class="chip" :aria-pressed="cfg.fonte === f.chave" :data-bi-fonte="f.chave"
                            @click="cfg.fonte !== f.chave && (cfg.fonte = f.chave, trocarFonte())">{{ f.nome }}</button>
                </div>
            </div>
            <div v-if="atalhos.length" class="bi-passo">
                <span class="bi-rotulo suave">Atalhos</span>
                <div class="bi-atalhos">
                    <button v-for="a in atalhos" :key="a.nome" type="button" class="bi-atalho" :data-dica="a.dica" @click="usarAtalho(a)">{{ a.nome }}</button>
                </div>
            </div>
            <!-- 2. o que medir -->
            <div class="bi-passo" data-bi-poco="valores">
                <span class="bi-rotulo"><b>2</b> Medir</span>
                <div class="bi-itens">
                    <span v-for="(v, i) in cfg.valores" :key="v.campo + v.agg" class="bi-chip">
                        <template v-if="v.campo === '*'">Quantidade de {{ fonte?.nome.toLowerCase() }}</template>
                        <template v-else>
                            <select v-model="v.agg" :aria-label="'Cálculo de ' + campoDe(v.campo)?.nome">
                                <option v-for="a in (campoDe(v.campo)?.tipo === 'numero' ? AGG_NUM : AGG_TXT)" :key="a[0]" :value="a[0]">{{ a[1] }}</option></select>
                            de {{ campoDe(v.campo)?.nome }}</template>
                        <button v-if="cfg.valores.length > 1" type="button" aria-label="Tirar medida" @click="tirar('valores', i)">×</button></span>
                    <select class="bi-mais" aria-label="Adicionar medida" @change="adicionar('valores', $event)">
                        <option value="">＋ medir também…</option>
                        <option v-if="!cfg.valores.some(v => v.campo === '*')" value="*">Quantidade de {{ fonte?.nome.toLowerCase() }}</option>
                        <optgroup v-if="numeros.length" label="Somar um número">
                            <option v-for="c in numeros" :key="c.chave" :value="c.chave">{{ c.nome }}</option></optgroup>
                        <optgroup label="Contar quantos diferentes">
                            <option v-for="c in dimensoes" :key="c.chave" :value="c.chave">{{ c.nome }}</option></optgroup>
                    </select>
                </div>
            </div>
            <!-- 3. agrupar (linhas) e comparar (colunas) -->
            <div v-for="poco in ['linhas', 'colunas']" :key="poco" class="bi-passo" :data-bi-poco="poco">
                <span class="bi-rotulo"><template v-if="poco === 'linhas'"><b>3</b> Agrupar por</template><template v-else><b>&nbsp;</b> Comparar por</template></span>
                <div class="bi-itens">
                    <span v-for="(k, i) in cfg[poco]" :key="k" class="bi-chip">{{ campoDe(k)?.nome }}
                        <select v-if="campoDe(k)?.tipo === 'data'" :value="k.split('@')[1]" :aria-label="'Agrupar ' + campoDe(k).nome" @change="trocarGrao(poco, i, $event.target.value)">
                            <option v-for="g in GRAOS" :key="g[0]" :value="g[0]">{{ g[1] }}</option></select>
                        <button type="button" :aria-label="'Tirar ' + campoDe(k)?.nome" @click="tirar(poco, i)">×</button></span>
                    <select v-if="cfg[poco].length < LIMITE[poco]" class="bi-mais" :aria-label="poco === 'linhas' ? 'Agrupar por' : 'Comparar por'" @change="adicionar(poco, $event)">
                        <option value="">{{ poco === 'linhas' ? (cfg.linhas.length ? '＋ e depois por…' : '＋ escolher campo…') : '＋ colunas por… (opcional)' }}</option>
                        <option v-for="c in livres" :key="c.chave" :value="c.chave">{{ c.nome }}{{ c.tipo === 'data' ? ' (data)' : '' }}</option>
                    </select>
                    <span v-if="poco === 'linhas' && !cfg.linhas.length && !cfg.colunas.length" class="suave pequeno">sem agrupar = um total só</span>
                </div>
            </div>
            <!-- 4. filtros -->
            <div class="bi-passo" data-bi-poco="filtros">
                <span class="bi-rotulo"><b>4</b> Filtrar</span>
                <div class="bi-itens">
                    <details v-for="(f, i) in cfg.filtros" :key="f.campo" class="bi-filtro" :data-bi-filtro="f.campo">
                        <summary class="bi-chip" :class="{ ativo: resumoFiltro(f) !== 'todos' }">{{ campoDe(f.campo)?.nome }}: {{ resumoFiltro(f) }}
                            <button type="button" :aria-label="'Tirar filtro ' + campoDe(f.campo)?.nome" @click.prevent="tirar('filtros', i)">×</button></summary>
                        <div class="bi-filtro-caixa">
                            <template v-if="campoDe(f.campo)?.tipo === 'texto'">
                                <div class="bi-filtro-acoes"><button type="button" class="link pequeno" @click="f.valores = (listas[cfg.fonte + '/' + f.campo] || []).map(o => o.valor)">marcar todos</button>
                                    <button type="button" class="link pequeno" @click="f.valores = []">limpar</button></div>
                                <label v-for="o in listas[cfg.fonte + '/' + f.campo] || []" :key="String(o.valor)"><input v-model="f.valores" type="checkbox" :value="o.valor">
                                    <span>{{ o.nome }}</span><small>{{ o.quantidade }}</small></label>
                                <span v-if="!(listas[cfg.fonte + '/' + f.campo] || []).length" class="suave pequeno">Sem valores.</span>
                            </template>
                            <template v-else-if="campoDe(f.campo)?.tipo === 'data'">
                                <div class="bi-filtro-acoes">
                                    <button v-for="p in PERIODOS" :key="p[0]" type="button" class="chip mini" @click="periodo(f, p[0])">{{ p[1] }}</button></div>
                                <label>De <input v-model="f.de" type="date"></label><label>Até <input v-model="f.ate" type="date"></label>
                            </template>
                            <template v-else>
                                <label>Mínimo <input v-model="f.min" type="number" step="any"></label><label>Máximo <input v-model="f.max" type="number" step="any"></label>
                            </template>
                        </div>
                    </details>
                    <select class="bi-mais" aria-label="Adicionar filtro" @change="adicionar('filtros', $event)">
                        <option value="">＋ filtrar por…</option>
                        <option v-for="c in (fonte?.campos || []).filter(c => !cfg.filtros.some(f => f.campo === c.chave))" :key="c.chave" :value="c.chave">{{ c.nome }}</option>
                    </select>
                    <span v-if="!cfg.filtros.length" class="suave pequeno">sem filtro: tudo o que você pode ver</span>
                </div>
            </div>
            <div v-if="cfg.linhas.length || cfg.colunas.length || cfg.filtros.length || cfg.valores.length > 1" class="bi-limpar">
                <button type="button" class="link pequeno" @click="trocarFonte">Começar do zero</button>
            </div>
        </div>

            <div class="cartao bi-resultado" data-bi-resultado :aria-busy="carregando">
                <div class="bi-so-impressao"><h1>{{ nome || 'Análise de ' + fonte?.nome }}</h1><p>{{ fonte?.nome }} · {{ sessao.empresa?.nome }} · gerado em {{ hoje }} por {{ sessao.usuario?.nome }}</p></div>
                <div class="bi-ver nao-imprimir">
                    <div class="abas-pilula" role="tablist" style="margin:0">
                        <button v-for="v in VIZ" :key="v[0]" role="tab" type="button" :aria-selected="cfg.viz === v[0]" :data-bi-viz="v[0]" @click="cfg.viz = v[0]">{{ v[1] }}</button>
                    </div>
                    <label v-if="visao && visao.meds.length > 1 && cfg.viz !== 'tabela' && cfg.viz !== 'numero'" class="filtro-inline"><span class="suave pequeno">Valor do gráfico</span>
                        <select v-model.number="cfg.medida"><option v-for="(m, i) in visao.meds" :key="m.chave" :value="i">{{ m.nome }}</option></select></label>
                    <label class="filtro-inline"><span class="suave pequeno">Ordem</span>
                        <select v-model="cfg.ordem"><option value="nome">Nome</option><option value="valor">Maior valor</option></select></label>
                </div>
                <div v-if="erro" class="bi-alerta erro" role="alert">{{ erro }}</div>
                <template v-else-if="visao">
                    <div v-if="cfg.viz === 'numero' || (!visao.nl && !visao.nc)" class="indicadores bi-numeros" data-bi-numeros>
                        <div v-for="(m, i) in visao.meds" :key="m.chave" class="cartao indicador"><div class="rotulo-ind">{{ m.nome }}</div>
                            <div class="valor" :title="fmtMed(m, visao.geral[i])">{{ fmtMed(m, visao.geral[i]) }}</div></div>
                    </div>
                    <template v-if="grafico">
                        <h2 class="bi-titulo-grafico">{{ grafico.titulo }}</h2>
                        <BiGrafico :tipo="cfg.viz" :categorias="grafico.categorias" :series="grafico.series" :fmt="grafico.fmt" :fmt-curto="grafico.fmtCurto" />
                        <p v-if="grafico.nota" class="suave pequeno">{{ grafico.nota }}</p>
                    </template>
                    <p v-if="r.cortado" class="bi-alerta aviso">O resultado é grande demais e foi cortado em 5.000 grupos. Use filtros ou agrupe por menos campos.</p>
                    <div v-if="visao.nl || visao.nc" class="tabela-rolagem" :class="{ alta: cfg.viz === 'tabela' }">
                        <table data-bi-tabela>
                            <thead><tr>
                                <th v-for="d in visao.dims.slice(0, visao.nl)" :key="d.chave">{{ d.nome }}</th>
                                <template v-if="visao.nc">
                                    <template v-for="c in visao.colunas" :key="c.chave"><th v-for="m in visao.meds" :key="m.chave" class="num">{{ c.rotulo }}<small v-if="visao.meds.length > 1"><br>{{ m.nome }}</small></th></template>
                                    <th v-for="m in visao.meds" :key="'t' + m.chave" class="num">Total<small v-if="visao.meds.length > 1"><br>{{ m.nome }}</small></th>
                                </template>
                                <template v-else><th v-for="m in visao.meds" :key="m.chave" class="num">{{ m.nome }}</th></template>
                            </tr></thead>
                            <tbody>
                                <tr v-for="l in visao.linhas" :key="chaveDe(l.chave)">
                                    <td v-for="(t, i) in l.rotulos" :key="i">{{ t }}</td>
                                    <template v-if="visao.nc"><template v-for="c in visao.colunas" :key="c.chave">
                                        <td v-for="(m, i) in visao.meds" :key="m.chave" class="num">{{ l.celulas[c.chave] ? fmtMed(m, l.celulas[c.chave][i]) : '' }}</td></template></template>
                                    <td v-for="(m, i) in visao.meds" :key="'t' + m.chave" class="num" :class="{ forte: visao.nc }">{{ fmtMed(m, l.total[i]) }}</td>
                                </tr>
                                <tr v-if="!visao.linhas.length"><td :colspan="visao.nl + visao.meds.length" class="vazio">Nenhum registro com estes filtros.</td></tr>
                            </tbody>
                            <tfoot v-if="visao.nl && visao.linhas.length"><tr class="bi-total">
                                <td :colspan="visao.nl">Total</td>
                                <template v-if="visao.nc"><template v-for="c in visao.colunas" :key="c.chave">
                                    <td v-for="(m, i) in visao.meds" :key="m.chave" class="num">{{ fmtMed(m, c.total[i]) }}</td></template></template>
                                <td v-for="(m, i) in visao.meds" :key="'g' + m.chave" class="num">{{ fmtMed(m, visao.geral[i]) }}</td>
                            </tr></tfoot>
                        </table>
                    </div>
                </template>
            </div>
    </div>
</template>

<style>
.bi-barra { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 16px; }
.bi-barra select { width: auto; max-width: 260px; padding: 7px 10px; }
.bi-barra input { padding: 7px 10px; }
.bi-espaco { flex: 1; }
.bi { display: grid; gap: 16px; }
.bi-abrir { display: inline-flex; align-items: center; gap: 6px; margin: 0; }
.bi-nome-campo { max-width: 240px; }
.bi-montar { display: grid; gap: 4px; }
.bi-passo { display: grid; grid-template-columns: 150px minmax(0, 1fr); gap: 10px; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--linha); }
.bi-passo:last-of-type { border-bottom: 0; }
.bi-rotulo { font-size: 13px; font-weight: 600; color: var(--titulo); display: inline-flex; align-items: center; gap: 8px; }
.bi-rotulo b { display: inline-grid; place-items: center; width: 22px; height: 22px; border-radius: 50%; background: var(--nevoa); color: var(--foco); font-size: 12px; }
.bi-rotulo.suave { color: var(--texto-suave); font-weight: 500; padding-left: 30px; }
.bi-fontes, .bi-atalhos, .bi-itens { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.bi-fontes .chip[aria-pressed="true"] { background: var(--primaria); color: var(--primaria-texto); border-color: var(--primaria); }
.bi-atalho { border: 1px dashed var(--borda-campo); background: none; border-radius: 999px; padding: 4px 12px; font: 500 12.5px Inter, sans-serif; color: var(--texto); cursor: pointer; }
.bi-atalho:hover { border-color: var(--foco); color: var(--foco); border-style: solid; }
.bi-mais { width: auto; max-width: 240px; padding: 4px 8px; font-size: 13px; border-style: dashed; color: var(--texto-suave); background: transparent; cursor: pointer; }
.bi-mais:hover { border-color: var(--foco); color: var(--titulo); }
.bi-chip.ativo { border-color: var(--foco); }
.bi-filtro-acoes { display: flex; flex-wrap: wrap; gap: 6px; padding-bottom: 6px; border-bottom: 1px solid var(--linha); }
.bi-limpar { text-align: right; }
@media (max-width: 700px) { .bi-passo { grid-template-columns: minmax(0, 1fr); gap: 4px; } .bi-rotulo.suave { padding-left: 0; } }
.bi .cartao { margin: 0; padding: 16px; }
.bi-meio { display: grid; gap: 16px; min-width: 0; }
.bi-campos ul { list-style: none; margin: 0 0 12px; padding: 0; }
.bi-campos li { display: flex; align-items: center; gap: 4px; padding: 4px 6px; border-radius: 6px; cursor: grab; }
.bi-campos li:hover { background: var(--hover); }
.bi-nome { flex: 1; min-width: 0; font-size: 14px; }
.bi-nome small { color: var(--texto-suave); }
.bi-campos li button {
    width: 24px; height: 24px; padding: 0; border: 1px solid var(--borda-campo); border-radius: 5px; background: var(--superficie);
    color: var(--titulo); font: 600 11px Inter, sans-serif; cursor: pointer;
}
.bi-campos li button:hover { border-color: var(--primaria); }
.bi-grupo { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; color: var(--texto-suave); margin: 8px 0 4px; }
.bi-pocos { display: grid; gap: 8px; }
.bi-poco { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-height: 40px; padding: 6px 8px; border: 1px dashed var(--borda-campo); border-radius: 6px; }
.bi-poco.sobre { border-color: var(--foco); background: var(--info-fundo); }
.bi-titulo { width: 68px; flex: none; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; color: var(--texto-suave); }
.bi-chip {
    display: inline-flex; align-items: center; gap: 6px; padding: 3px 4px 3px 10px; font-size: 13px; border-radius: 999px;
    background: var(--nevoa); border: 1px solid var(--linha); color: var(--titulo);
}
.bi-chip select { width: auto; padding: 1px 4px; font-size: 12px; border-radius: 4px; }
.bi-chip button { border: 0; background: none; padding: 0 6px; font-size: 16px; line-height: 1; color: var(--texto-suave); cursor: pointer; }
.bi-chip button:hover { color: var(--vermelho); }
.bi-filtro { position: relative; }
.bi-filtro summary { list-style: none; cursor: pointer; }
.bi-filtro summary::-webkit-details-marker { display: none; }
.bi-filtro-caixa {
    position: absolute; z-index: 6; top: calc(100% + 4px); left: 0; min-width: 240px; max-height: 300px; overflow: auto; display: grid; gap: 6px;
    padding: 10px; background: var(--superficie); border: 1px solid var(--borda-campo); border-radius: 6px; box-shadow: 0 6px 18px rgba(0, 0, 0, .14);
}
.bi-filtro-caixa label { display: flex; align-items: center; gap: 8px; margin: 0; font-weight: 400; font-size: 14px; }
.bi-filtro-caixa label input[type=checkbox] { width: auto; }
.bi-filtro-caixa label small { margin-left: auto; color: var(--texto-suave); }
.bi-ver { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-bottom: 16px; }
.bi-titulo-grafico { font-size: 15px; margin: 0 0 8px; }
.bi-numeros { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); margin-bottom: 16px; }
.bi-resultado td.forte, .bi-total td { font-weight: 600; color: var(--titulo); }
.bi-resultado th small { font-weight: 400; }
.bi-resultado .tabela-rolagem { margin-top: 12px; }
.bi-alerta { padding: 10px 14px; margin: 0 0 16px; border-radius: var(--raio-cartao); border: 1px solid; font-size: 14px; }
.bi-alerta.erro { background: var(--erro-fundo); color: var(--erro-texto); border-color: var(--erro-borda); }
.bi-alerta.aviso { background: var(--aviso-fundo); color: var(--aviso-texto); border-color: var(--aviso-borda); }
.bi-so-impressao { display: none; }
@media print {
    .faixa-suporte, .faixa-teste { display: none !important; }
    .bi { display: block; }
    .bi .cartao.bi-resultado { border: 0; padding: 0; }
    .bi-so-impressao { display: block; margin-bottom: 16px; }
    .bi-so-impressao h1 { margin: 0 0 4px; }
    .bi-so-impressao p { margin: 0; color: #555; font-size: 13px; }
    .bi-resultado .tabela-rolagem { overflow: visible; max-height: none; }
    .bi-resultado .tabela-rolagem thead th { position: static; }
}
</style>
