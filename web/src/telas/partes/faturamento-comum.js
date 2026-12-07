// Faturamento mensal: o que o bloco da ficha, a coluna da Carteira e a aba dos Relatórios dividem
// (nome do mês e o jeito de escrever uma variação: seta + sinal + texto, nunca só a cor).
import { reais } from '@/util/formato.js';

const CURTOS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const LONGOS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];

/** "2026-07" -> "jul/26". */
export const mesCurto = m => (m ? `${CURTOS[Number(m.slice(5, 7)) - 1]}/${m.slice(2, 4)}` : '');
/** "2026-07" -> "julho de 2026". */
export const mesLongo = m => (m ? `${LONGOS[Number(m.slice(5, 7)) - 1]} de ${m.slice(0, 4)}` : '');
/** O mês a `n` meses de "2026-07" (n negativo = para trás). */
export function somarMeses(m, n) {
    const t = Number(m.slice(0, 4)) * 12 + Number(m.slice(5, 7)) - 1 + n;
    return `${Math.floor(t / 12)}-${String(t % 12 + 1).padStart(2, '0')}`;
}
/** O mês corrente, "2026-07". */
export function mesDeHoje() {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

const umaCasa = n => Math.abs(Number(n)).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

/** "+25,0%" / "−60,0%" / "0,0%". */
export function pctTexto(pct) {
    const n = Number(pct);
    return (n > 0 ? '+' : n < 0 ? '−' : '') + umaCasa(n) + '%';
}

/** Como mostrar uma subida ou queda: { classe: 'fat-sobe' | 'fat-desce' | 'fat-igual', seta, lido }.
    `lido` é a palavra para leitor de tela (a seta fica escondida dele). */
export function sentido(n) {
    const v = Number(n);
    if (v > 0) return { classe: 'fat-sobe', seta: '▲', lido: 'subiu' };
    if (v < 0) return { classe: 'fat-desce', seta: '▼', lido: 'caiu' };
    return { classe: 'fat-igual', seta: '=', lido: 'igual' };
}

/** Diferença em reais com sinal: "+R$ 300,50" / "−R$ 600,00". */
export function difTexto(valor) {
    const n = Number(valor);
    return (n > 0 ? '+' : n < 0 ? '−' : '') + reais(Math.abs(n));
}
