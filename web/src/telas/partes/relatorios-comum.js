// Relatório de vendas: o que a tela (telas/Relatorios.vue) e o gráfico (partes/GraficoEvolucao.vue) dividem,
// e o estado que sobrevive entre visitas (no antigo, o topo do módulo telas/relatorios.js).
import { reactive } from 'vue';
import { reais, data } from '@/util/formato.js';

/** Período escolhido: 'mes' | 'mes-passado' | '90' | 'ano' | 'outro' (com de/ate). */
export const estado = reactive({ periodo: 'mes', de: null, ate: null });

// ---------- preferências da pessoa (ficam guardadas no navegador) ----------
const CHAVE = 'vantia.relatorios';
export const PADRAO = {
    agrupar: 'vendedor', ordem: { col: 'valorGanho', dir: 'desc' }, graficos: true,
    gInd: 'valorGanho', gOrdem: 'desc', gQtd: '10', eInd: 'valorGanho', eTipo: 'linha',
    mOrdem: { col: 'quantidade', dir: 'desc' },
};
export const pref = reactive((() => {
    try { return { ...PADRAO, ...JSON.parse(localStorage.getItem(CHAVE) || '{}') }; } catch { return { ...PADRAO }; }
})());
export const guardar = () => { try { localStorage.setItem(CHAVE, JSON.stringify(pref)); } catch { /* sem armazenamento: vale só agora */ } };

// ---------- séries do gráfico de evolução ----------
const COMPACTO = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', notation: 'compact', maximumFractionDigits: 1 });
/** chave -> [nome, formato completo, formato curto (eixo)] */
export const SERIES = {
    valorGanho: ['Valor ganho', reais, v => COMPACTO.format(v)],
    ganhas: ['Ganhas', String, String],
    criadas: ['Criadas', String, String],
    perdidas: ['Perdidas', String, String],
};
export const TRECHO = { DIA: 'dia', SEMANA: 'semana', MES: 'mês' };

export function rotuloTrecho(dia, agrupamento, longo = false) {
    const d = new Date(dia + 'T00:00:00');
    if (agrupamento === 'MES') return d.toLocaleDateString('pt-BR', longo ? { month: 'long', year: 'numeric' } : { month: 'short', year: '2-digit' });
    if (!longo) return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
    return agrupamento === 'SEMANA' ? 'Semana de ' + data(dia) : data(dia);
}
