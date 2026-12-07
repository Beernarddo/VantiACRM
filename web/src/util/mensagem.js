// Modelos de mensagem: variáveis e preenchimento (de mensagem.js). O "Enviar mensagem" em si é o componente
// FormMensagem.vue, aberto por `enviarMensagem({...})` de util/formularios.js.
// A lista de modelos em cache fica em util/dados.js (modelos, esquecerModelos); reexportada aqui por conveniência.
export { modelos, esquecerModelos } from './dados.js';

export const VARIAVEIS = {
    '{primeiro_nome}': 'primeiro nome do contato', '{nome}': 'nome completo do contato',
    '{empresa}': 'empresa do cliente', '{vendedor}': 'seu nome', '{minha_empresa}': 'sua empresa',
};

/** Troca as variáveis do modelo. v = { nome, empresa, vendedor, minhaEmpresa }. */
export function preencher(texto, v) {
    return String(texto || '')
        .replaceAll('{primeiro_nome}', (v.nome || '').split(' ')[0])
        .replaceAll('{nome}', v.nome || '')
        .replaceAll('{empresa}', v.empresa || '')
        .replaceAll('{vendedor}', v.vendedor || '')
        .replaceAll('{minha_empresa}', v.minhaEmpresa || '');
}
