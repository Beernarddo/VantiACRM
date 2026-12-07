// O que esta empresa vê: módulos do plano (liberados pela Vantia no Console) e a personalização
// (menu e campos da oportunidade). O app.js chama definirPerfil() sempre que lê o /api/eu.
const ORIGINAIS = { produto: 'Produto', tipo: 'Tipo', mensalidade: 'Mensalidade', instalacao: 'Instalação', valor: 'Valor total' };
const TIPOS_PADRAO = ['Nova venda', 'Upgrade', 'Renovação', 'Downgrade', 'Migração', 'Outro'];
// Item do menu/tela que depende de um módulo do plano.
const DO_PLANO = { leads: 'leads', portfolio: 'propostas' };

let atual = null;
let modulos = null;

export function definirPerfil(personalizacao, modulosDoPlano) {
    atual = personalizacao || null;
    modulos = modulosDoPlano ? new Set(modulosDoPlano) : null;
}

/** O plano inclui o módulo? (leads, whatsapp, lojas, previsao, automacoes, propostas, metas, integracoes) */
export const temModulo = k => !modulos || modulos.has(k);

/** Item ligado: o plano inclui e a personalização não desligou (relacionamento, conversas, agenda, portfolio, leads). */
export const moduloLigado = k => !(atual?.modulosDesligados || []).includes(k) && (!DO_PLANO[k] || temModulo(DO_PLANO[k]));

/** { visivel, rotulo } de um campo fixo da oportunidade. */
export function campoOp(k) {
    const c = atual?.campos?.[k];
    return { visivel: k === 'valor' || c?.visivel !== false, rotulo: c?.rotulo || ORIGINAIS[k] };
}

/** Opções do campo "Tipo" (no e-commerce vira "Canal": WhatsApp, Loja virtual...). */
export const tiposOp = () => (atual?.tipos?.length ? atual.tipos : TIPOS_PADRAO);
