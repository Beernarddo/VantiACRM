// Campos fixos da oportunidade (Produto, Tipo, Mensalidade, Instalação, Valor) conforme a personalização
// da empresa. Par dos componentes CamposProdutoTipo.vue e CamposValores.vue.
import { useSessao } from '../lojas/sessao.js';
import { lerValor, valorParaInput } from './formato.js';

/** { visivel, rotulo } de 'produto' | 'tipo' | 'mensalidade' | 'instalacao' | 'valor'. */
export const campoOp = k => useSessao().campoOp(k);
/** Opções do campo "Tipo". */
export const tiposOp = () => useSessao().tiposOp();

/**
 * Estado inicial dos campos fixos num formulário (textos, como o usuário digita):
 *   const f = reactive({ titulo: '', ...fixosIniciais(op) });
 */
export function fixosIniciais(op, inicial = {}) {
    return {
        produto: op?.produto || inicial.produto || '',
        tipo: op?.tipo || '',
        mensalidade: valorParaInput(op?.mensalidade),
        instalacao: valorParaInput(op?.instalacao),
        valor: valorParaInput(op?.valor),
    };
}

/**
 * Lê do estado do formulário os campos fixos, prontos para o corpo da API. Os escondidos pela
 * personalização mantêm o que já havia em `op` (não apagam dado antigo). Lança erro se um valor for inválido.
 */
export function lerFixos(f, op) {
    const manter = (k, lido) => (campoOp(k).visivel ? lido : (op?.[k] ?? null));
    return {
        produto: manter('produto', f.produto), tipo: manter('tipo', f.tipo || null),
        mensalidade: manter('mensalidade', lerValor(f.mensalidade)), instalacao: manter('instalacao', lerValor(f.instalacao)),
        valor: lerValor(f.valor),
    };
}
