// Estado do Console compartilhado entre a casca, as telas e os modais (o que no console.js antigo eram as
// variáveis soltas `eu` e `modulos`), mais os formatos e as ações usadas em mais de uma tela.
import { reactive } from 'vue';
import { post } from './api.js';
import { aviso } from '../util/aviso.js';

export const estado = reactive({
    /** Operador logado (GET /eu). */
    eu: null,
    /** Módulos vendidos, com o preço como extra (GET /modulos). */
    modulos: [],
    /** Título da barra do topo (o nome da tela, ou o nome da conta na ficha dela). */
    titulo: '',
    /** Trocar este número abre de novo a tela atual. */
    vez: 0,
});

/** As telas do menu, na ordem: endereço -> [nome, traços do ícone]. Endereço desconhecido cai no painel. */
export const TELAS = {
    painel: ['Painel', '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>'],
    contas: ['Contas dos clientes', '<path d="M3 21h18"/><path d="M5 21V7l8-4 8 4v14"/><path d="M9 9h1m4 0h1M9 13h1m4 0h1"/>'],
    planos: ['Planos e preços', '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M8 15h3"/>'],
    equipe: ['Equipe Vantia', '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/>'],
    auditoria: ['Auditoria', '<path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="M9 12h6M9 16h4"/>'],
    conta: ['Minha conta', '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'],
};

// ---------- formatação ----------

const BRL = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
/** 1500.5 -> "R$ 1.500,50"; sem valor -> "—" (plano ou conta sem preço definido). */
export const reais = v => (v == null ? '—' : BRL.format(Number(v)));
/** "2026-12-01" -> "01/12/2026" ("—" se vazio). */
export const dia = iso => (iso ? new Date(iso + (iso.length === 10 ? 'T12:00:00' : '')).toLocaleDateString('pt-BR') : '—');
/** Dias de hoje até a data (negativo = já passou). */
export const diasAte = iso => Math.round((new Date(iso + 'T12:00:00') - new Date(new Date().toDateString() + ' 12:00')) / 86400000);
/** "450" / "450,00" / "R$ 1.450,50" -> número; vazio -> null; texto que não é número -> NaN. */
export const numero = s => {
    const t = String(s ?? '').trim().replace(/\s|R\$/g, '');
    if (!t) return null;
    const n = Number(t.includes(',') ? t.replace(/\./g, '').replace(',', '.') : t);
    return Number.isFinite(n) ? n : NaN;
};
/** Número -> texto do campo de valor ("450,5"); vazio se não há valor. */
export const valorCampo = v => (v == null ? '' : String(v).replace('.', ','));

export const nomeModulo = k => estado.modulos.find(m => m.chave === k)?.nome || k;

/** Motivo que o servidor grava quando o teste acaba: é assim que se sabe que a suspensão foi do teste. */
export const MOTIVO_TESTE = 'O período de teste grátis terminou';

// ---------- ações usadas em mais de uma tela ----------

/** "Configurar": abre o CRM do cliente numa aba de suporte (1 hora, fica no histórico da conta). */
export async function configurar(contaId) {
    const aba = window.open('', '_blank'); // abre já (antes do await) para o navegador não bloquear
    try {
        const s = await post(`/contas/${contaId}/suporte`);
        if (aba) aba.location.href = s.url; else location.href = s.url;
    } catch (e) { aba?.close(); aviso(e.message, 'erro'); }
}
