// Buscas compartilhadas, guardadas em memória enquanto a aba está aberta (cada uma devolve uma Promise).
// Quem altera o cadastro de origem chama o "esquecer" correspondente para a próxima leitura vir do servidor.
// O que está guardado vale só para a sessão que buscou: trocou o login (outro token), busca de novo.
import { api, sessao as tokens } from '../api.js';

let dono = null;
function conferirDono() {
    const t = tokens.token();
    if (t !== dono) { esquecerTudo(); dono = t; }
}

// ---------- campos personalizados ----------
const cacheCampos = {};
/** Campos ativos de 'CLIENTE', 'CONTATO', 'LEAD' ou 'OPORTUNIDADE'. Se a busca falhar, devolve []. */
export function camposDe(ent) {
    conferirDono();
    return (cacheCampos[ent] ||= api.get('/api/campos?entidade=' + ent).catch(() => { delete cacheCampos[ent]; return []; }));
}
export function esquecerCampos() { for (const k in cacheCampos) delete cacheCampos[k]; }

// ---------- opções do relacionamento: { farois, periodicidades, motivos, tipos } ----------
let cacheOpcoesCrm = null;
export function opcoesCrm() {
    conferirDono();
    return (cacheOpcoesCrm ||= api.get('/api/crm/opcoes').catch(e => { cacheOpcoesCrm = null; throw e; }));
}

// ---------- equipe (para os campos e filtros de responsável) ----------
let cacheEquipe = null;
/** Lista resumida dos usuários: [{ id, nome, ... }]. */
export function equipe() {
    conferirDono();
    return (cacheEquipe ||= api.get('/api/usuarios/resumo').catch(e => { cacheEquipe = null; throw e; }));
}
export function esquecerEquipe() { cacheEquipe = null; }

// ---------- modelos de mensagem ----------
let cacheModelos = null;
export function modelos() {
    conferirDono();
    return (cacheModelos ||= api.get('/api/modelos').catch(e => { cacheModelos = null; throw e; }));
}
export function esquecerModelos() { cacheModelos = null; }

/** Esquece tudo o que estava guardado. */
export function esquecerTudo() {
    esquecerCampos();
    esquecerEquipe();
    esquecerModelos();
    cacheOpcoesCrm = null;
}
