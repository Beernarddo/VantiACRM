// Tabelas de preço: funções puras usadas pelas telas do Portfólio e pela oportunidade ("Da tabela de preço").
// São as funções que o antigo telas/tabelas-preco.js exportava, com os mesmos nomes:
//
//   import { TIPOS, numero, formatar, lerColado } from '@/telas/partes/tabelas-preco.js';
//
// As telas em si são componentes: TabelasPreco.vue (lista), TabelaPreco.vue (ver) e TabelaPrecoEditor.vue (editar).
import { reais } from '@/util/formato.js';

export const TIPOS = { TEXTO: 'Texto', MOEDA: 'R$', NUMERO: 'Número', PERCENTUAL: '%' };

/** "1.234,56", "1234.56", "R$ 99,90", "15%" -> número (ou null). Igual ao servidor. */
export function numero(v) {
    let s = String(v ?? '').replace('R$', '').replace('%', '').replace(/\s/g, '').trim();
    if (!s) return null;
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    return Number.isFinite(n) ? n : null;
}

export function formatar(v, tipo) {
    if (v == null || v === '') return '';
    const n = numero(v);
    if (tipo === 'MOEDA' && n != null) return reais(n);
    if (tipo === 'PERCENTUAL' && n != null) return n.toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + '%';
    if (tipo === 'NUMERO' && n != null) return n.toLocaleString('pt-BR', { maximumFractionDigits: 4 });
    return String(v);
}

/** Texto copiado do Excel/Planilhas (tab entre colunas, quebra entre linhas) -> matriz. */
export function lerColado(texto) {
    const linhas = String(texto).replace(/\r/g, '').split('\n');
    while (linhas.length && linhas[linhas.length - 1] === '') linhas.pop();
    return linhas.map(l => l.split('\t'));
}

/** Tipo provável de uma coluna colada, pelo nome e pelos valores. */
export function adivinharTipo(nome, valores) {
    const preenchidos = valores.filter(v => v !== '' && v != null);
    if (!preenchidos.length) return 'TEXTO';
    if (preenchidos.every(v => /%\s*$/.test(v))) return 'PERCENTUAL';
    if (preenchidos.every(v => numero(v) != null)) {
        return /R\$|pre[çc]o|valor|mensal|instala|taxa|total/i.test(nome) || preenchidos.some(v => /R\$|,\d{2}$/.test(v)) ? 'MOEDA' : 'NUMERO';
    }
    return 'TEXTO';
}

/** Baixa a tabela como CSV (separador ";", com BOM para o Excel abrir com acentos). */
export function baixarCsv(t) {
    const cel = v => { const s = String(v ?? ''); return /[";\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const texto = [t.colunas.map(c => cel(c.nome)).join(';'), ...t.linhas.map(l => t.colunas.map((c, i) => cel(l[i])).join(';'))].join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + texto], { type: 'text/csv;charset=utf-8' }));
    a.download = t.nome.replace(/[\\/:*?"<>|]/g, '_') + '.csv';
    document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}
