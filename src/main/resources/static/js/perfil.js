// Personalização da empresa (Configurações › Personalização): módulos desligados, rótulo e
// visibilidade dos campos da oportunidade e opções do "Tipo". O app.js chama definirPerfil()
// sempre que lê o /api/eu; as telas e formulários só consultam.
const ORIGINAIS = { produto: 'Produto', tipo: 'Tipo', mensalidade: 'Mensalidade', instalacao: 'Instalação', valor: 'Valor total' };
const TIPOS_PADRAO = ['Nova venda', 'Upgrade', 'Renovação', 'Downgrade', 'Migração', 'Outro'];

let atual = null;

export function definirPerfil(p) { atual = p || null; }

/** Módulo do menu ligado? (relacionamento, agenda, portfolio, leads) */
export const moduloLigado = k => !(atual?.modulosDesligados || []).includes(k);

/** { visivel, rotulo } de um campo fixo da oportunidade. */
export function campoOp(k) {
    const c = atual?.campos?.[k];
    return { visivel: k === 'valor' || c?.visivel !== false, rotulo: c?.rotulo || ORIGINAIS[k] };
}

/** Opções do campo "Tipo" (no e-commerce vira "Canal": WhatsApp, Loja virtual...). */
export const tiposOp = () => (atual?.tipos?.length ? atual.tipos : TIPOS_PADRAO);
