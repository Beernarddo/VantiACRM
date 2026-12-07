<!-- Agenda (#/agenda): calendário do mês com os compromissos e os feriados nacionais (de telas/agenda.js).
     A visão em Lista (#/agenda/hoje, /atrasadas...) é a partes/Atividades.vue, desenhada daqui. -->
<script>
import { reactive } from 'vue';

// Mês aberto e responsável sobrevivem entre visitas à tela.
const estado = reactive({ ano: null, mes: null, resp: null });
</script>

<script setup>
import { inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { equipe } from '@/util/dados.js';
import { TIPO_ATIVIDADE } from '@/util/formato.js';
import { abrirModal, formAtividade } from '@/util/formularios.js';
import Atividades from './partes/Atividades.vue';
import DiaAgenda from './partes/DiaAgenda.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();
const app = inject('app');

const LISTA = ['atrasadas', 'hoje', 'proximas', 'sem-prazo', 'concluidas'];
const MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];
const DIAS = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'];
const TIPOS_LEGENDA = ['TAREFA', 'REUNIAO', 'LIGACAO', 'EMAIL', 'WHATSAPP', 'NOTA'];
const MAX_NO_DIA = 4;

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const hora = s => (s && s.length >= 16 ? s.slice(11, 16) : '');
const comHora = a => (hora(a.prazo) && hora(a.prazo) !== '00:00' ? hora(a.prazo) : '');

/** Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher). */
function pascoa(ano) {
    const a = ano % 19, b = Math.floor(ano / 100), c = ano % 100, d = Math.floor(b / 4), e = b % 4;
    const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const mes = Math.floor((h + l - 7 * m + 114) / 31), dia = ((h + l - 7 * m + 114) % 31) + 1;
    return new Date(ano, mes - 1, dia);
}

/** Feriados nacionais (e os facultativos mais comuns) do ano: { "2026-12-25": {nome, tipo} }. */
function feriados(ano) {
    const f = {};
    const fixo = (m, d, nome) => { f[`${ano}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`] = { nome, tipo: 'NACIONAL' }; };
    fixo(1, 1, 'Confraternização Universal'); fixo(4, 21, 'Tiradentes'); fixo(5, 1, 'Dia do Trabalho');
    fixo(9, 7, 'Independência'); fixo(10, 12, 'N. Sra. Aparecida'); fixo(11, 2, 'Finados');
    fixo(11, 15, 'Proclamação da República'); fixo(11, 20, 'Consciência Negra'); fixo(12, 25, 'Natal');
    const p = pascoa(ano);
    const rel = (dias, nome, tipo) => { const d = new Date(p); d.setDate(d.getDate() + dias); f[iso(d)] = { nome, tipo }; };
    rel(-48, 'Carnaval', 'FACULTATIVO'); rel(-47, 'Carnaval', 'FACULTATIVO');
    rel(-2, 'Sexta-feira Santa', 'NACIONAL'); rel(60, 'Corpus Christi', 'FACULTATIVO');
    return f;
}

const modoLista = LISTA.includes(props.params[0]);

/** O calendário que está na tela (montado a cada busca): mês, indicadores e os 42 dias da grade. */
const cal = ref(null);
const time = ref([]);
let ultima = 0;

async function carregar() {
    const minha = ++ultima;
    const hoje = new Date();
    if (estado.ano == null) { estado.ano = hoje.getFullYear(); estado.mes = hoje.getMonth(); }
    const ano = estado.ano, mes = estado.mes;
    const primeiro = new Date(ano, mes, 1);
    const inicioGrade = new Date(primeiro); inicioGrade.setDate(1 - primeiro.getDay());
    const fimGrade = new Date(inicioGrade); fimGrade.setDate(inicioGrade.getDate() + 41);
    const resp = estado.resp ? '&responsavelId=' + estado.resp : '';

    const [itens, atrasadas, pessoas] = await Promise.all([
        api.get(`/api/atividades/calendario?de=${iso(inicioGrade)}&ate=${iso(fimGrade)}${resp}`),
        api.get('/api/atividades?filtro=atrasadas' + resp),
        sessao.gerencia ? equipe() : Promise.resolve([]),
    ]);
    if (minha !== ultima) return;   // chegou uma busca mais nova

    const fer = { ...feriados(ano - (mes === 0 ? 1 : 0)), ...feriados(ano), ...feriados(ano + (mes === 11 ? 1 : 0)) };
    const porDia = {};
    for (const a of itens) {
        const quando = a.prazo || a.concluidaEm;
        if (!quando) continue;
        (porDia[quando.slice(0, 10)] ||= []).push(a);
    }
    const hojeIso = iso(hoje);
    const fimSemana = new Date(hoje); fimSemana.setDate(hoje.getDate() + (6 - hoje.getDay()));
    const pendentes = itens.filter(a => !a.concluida && a.prazo);

    const dias = [];
    for (let i = 0; i < 42; i++) {
        const d = new Date(inicioGrade); d.setDate(inicioGrade.getDate() + i);
        const k = iso(d);
        dias.push({
            k, numero: d.getDate(), lista: porDia[k] || [], feriado: fer[k] || null,
            fora: d.getMonth() !== mes, hoje: k === hojeIso, fds: d.getDay() === 0 || d.getDay() === 6,
        });
    }
    time.value = pessoas;
    cal.value = {
        ano, mes, dias, atrasadas: atrasadas.total,
        outroMes: ano !== hoje.getFullYear() || mes !== hoje.getMonth(),
        deHoje: pendentes.filter(a => a.prazo.slice(0, 10) === hojeIso).length,
        daSemana: pendentes.filter(a => a.prazo.slice(0, 10) >= hojeIso && a.prazo.slice(0, 10) <= iso(fimSemana)).length,
        feriadosMes: Object.keys(fer).filter(k => k.startsWith(`${ano}-${String(mes + 1).padStart(2, '0')}`)).length,
    };
}
const recarregar = () => carregar().catch(e => aviso(e.message, 'erro'));

if (!modoLista) await carregar();

const celular = () => matchMedia('(max-width: 860px)').matches;

/** Abre o "Novo compromisso" (reunião), já no dia clicado quando há um. */
async function marcar(prazoInicial) {
    if (await formAtividade({ tipoInicial: 'REUNIAO', prazoInicial })) recarregar();
}
function mudarMes(delta) {
    const d = new Date(estado.ano, estado.mes + delta, 1);
    estado.ano = d.getFullYear(); estado.mes = d.getMonth();
    recarregar();
}
function voltarParaHoje() {
    const hoje = new Date();
    estado.ano = hoje.getFullYear(); estado.mes = hoje.getMonth();
    recarregar();
}
function escolherResponsavel(ev) { estado.resp = ev.target.value || null; recarregar(); }

async function abrirDia(dia) {
    const r = await abrirModal(DiaAgenda, { dia: dia.k, feriado: dia.feriado, lista: dia.lista });
    if (r === 'mudou') recarregar();
    else if (r === 'marcar') marcar(dia.k + 'T09:00');
}
async function abrirItem(a) {
    if (await formAtividade({ atividade: a })) recarregar();
}
function clicouDia(dia) {
    // No celular o dia é pequeno: abre a lista do dia. No computador: marca um compromisso no dia.
    if (celular() || dia.lista.length > MAX_NO_DIA) return abrirDia(dia);
    marcar(dia.k + 'T09:00');
}
</script>

<template>
    <Atividades v-if="modoLista" :params="params" />

    <template v-else>
        <div class="cabecalho" style="margin-bottom:16px">
            <div><h1>Agenda</h1><p class="suave">Compromissos, tarefas e ligações da {{ sessao.gerencia ? 'equipe' : 'sua carteira' }}, com os feriados nacionais.</p></div>
            <div class="acoes-ficha">
                <div class="periodo" role="group" aria-label="Visão">
                    <button type="button" aria-pressed="true">Calendário</button>
                    <button type="button" @click="app.ir('agenda/hoje')">Lista</button>
                </div>
                <button class="botao" type="button" @click="marcar()">Novo compromisso</button>
            </div>
        </div>

        <div class="indicadores">
            <a class="indicador-link" href="#/agenda/atrasadas"><div class="cartao indicador"><div class="rotulo-ind">Atrasadas</div>
                <div class="valor" :class="{ atrasada: cal.atrasadas }">{{ cal.atrasadas }}</div><div class="detalhe">ver lista</div></div></a>
            <a class="indicador-link" href="#/agenda/hoje"><div class="cartao indicador"><div class="rotulo-ind">Para hoje</div><div class="valor">{{ cal.deHoje }}</div><div class="detalhe">pendentes</div></div></a>
            <div class="cartao indicador"><div class="rotulo-ind">Até o fim da semana</div><div class="valor">{{ cal.daSemana }}</div><div class="detalhe">pendentes</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Feriados no mês</div><div class="valor">{{ cal.feriadosMes }}</div><div class="detalhe">nacionais e facultativos</div></div>
        </div>

        <section class="cartao calendario">
            <div class="cal-topo">
                <button class="botao secundario" type="button" @click="mudarMes(-1)">Anterior</button>
                <div class="cal-titulo">
                    <h2>{{ MESES[cal.mes] }} de {{ cal.ano }}</h2>
                    <button v-if="cal.outroMes" class="link pequeno" type="button" @click="voltarParaHoje">voltar para hoje</button>
                </div>
                <div class="acoes-ficha">
                    <select v-if="sessao.gerencia" data-resp aria-label="Responsável" style="width:auto" @change="escolherResponsavel">
                        <option value="" :selected="!estado.resp">Toda a equipe</option>
                        <option v-for="u in time" :key="u.id" :value="u.id" :selected="String(u.id) === String(estado.resp ?? '')">{{ u.nome }}</option>
                    </select>
                    <button class="botao secundario" type="button" @click="mudarMes(1)">Próximo</button>
                </div>
            </div>
            <div class="cal-grade" role="grid" :aria-label="`${MESES[cal.mes]} de ${cal.ano}`">
                <div v-for="d in DIAS" :key="d" class="cal-cab" role="columnheader">{{ d }}</div>
                <div v-for="dia in cal.dias" :key="dia.k" class="cal-dia" :class="{ fora: dia.fora, hoje: dia.hoje, feriado: dia.feriado, fds: dia.fds }"
                     role="gridcell" :data-dia="dia.k" tabindex="-1" @click="clicouDia(dia)">
                    <div class="cal-num"><span>{{ dia.numero }}</span><span v-if="dia.lista.length" class="cal-qtd">{{ dia.lista.length }}</span></div>
                    <div v-if="dia.feriado" class="cal-feriado">{{ dia.feriado.nome }} <span class="selo-mini">{{ dia.feriado.tipo }}</span></div>
                    <button v-for="a in dia.lista.slice(0, MAX_NO_DIA)" :key="a.id" type="button" class="cal-item"
                            :class="['tipo-' + a.tipo.toLowerCase(), { feito: a.concluida, atrasado: a.atrasada }]"
                            :title="`${TIPO_ATIVIDADE[a.tipo]}: ${a.titulo} · ${a.responsavel.nome}`" @click.stop="abrirItem(a)">
                        <template v-if="comHora(a)"><b>{{ comHora(a) }}</b>{{ ' ' }}</template>{{ a.titulo }}
                    </button>
                    <button v-if="dia.lista.length > MAX_NO_DIA" type="button" class="link pequeno cal-mais" @click.stop="abrirDia(dia)">+{{ dia.lista.length - MAX_NO_DIA }} mais</button>
                </div>
            </div>
            <div class="cal-legenda pequeno suave">
                <span v-for="t in TIPOS_LEGENDA" :key="t"><i class="cal-cor" :class="'tipo-' + t.toLowerCase()"></i>{{ TIPO_ATIVIDADE[t] }}</span>
                <span>Clique num dia para marcar um compromisso.</span>
            </div>
        </section>
    </template>
</template>
