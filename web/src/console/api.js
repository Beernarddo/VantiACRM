// Conversa do Console com o servidor (/api/console/...). O token do Console fica guardado separado do token
// do CRM: a mesma pessoa pode estar logada nos dois, na mesma máquina, sem um derrubar o outro.
//
//   import { get, post, put } from './api.js';
//   const contas = await get('/contas');            // GET /api/console/contas

const CHAVE = 'vantia.console.token';

export const token = () => { try { return localStorage.getItem(CHAVE); } catch { return null; } };
/** Guarda o token; `guardar(null)` apaga (sair). */
export const guardar = t => { try { if (t) localStorage.setItem(CHAVE, t); else localStorage.removeItem(CHAVE); } catch { } };

/** Chamado quando o servidor recusa a sessão (token vencido, operador desativado): o App volta ao login. */
let aoPerderSessao = () => { };
export function quandoPerderSessao(fn) { aoPerderSessao = fn; }

async function api(metodo, url, corpo) {
    const h = { Accept: 'application/json' };
    if (token()) h.Authorization = 'Bearer ' + token();
    if (corpo !== undefined) h['Content-Type'] = 'application/json';
    let r;
    try { r = await fetch('/api/console' + url, { method: metodo, headers: h, body: corpo === undefined ? undefined : JSON.stringify(corpo) }); }
    catch { throw new Error('Sem conexão com o servidor.'); }
    let d = null;
    try { d = await r.json(); } catch { }
    if (r.status === 401 && !url.startsWith('/publico/')) { guardar(null); aoPerderSessao(); throw new Error(d?.erro || 'Entre de novo.'); }
    if (!r.ok) throw new Error(d?.erro || 'Algo deu errado.');
    return d;
}

export const get = u => api('GET', u);
export const post = (u, c = {}) => api('POST', u, c);
export const put = (u, c) => api('PUT', u, c);
