// Chave do provide/inject entre abrirModal (util/modais.js) e o <Modal>. Fica separada para os dois
// arquivos não dependerem um do outro em círculo. As telas não usam isto: usam useModal() de modais.js.
export const CHAVE_MODAL = Symbol('modal');

/** Modais abertos, na ordem em que abriram (Esc fecha só o de cima). */
export const pilhaModais = [];
