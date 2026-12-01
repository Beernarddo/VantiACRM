// Conversa com o servidor. O token fica no navegador e vai no cabeçalho Authorization.

const CHAVE = 'vantia.token';

export const sessao = {
    token() {
        try { return localStorage.getItem(CHAVE); } catch { return null; }
    },
    salvar(token) {
        try { localStorage.setItem(CHAVE, token); } catch { /* modo privado: vale só nesta aba */ }
        tokenMemoria = token;
    },
    sair() {
        try { localStorage.removeItem(CHAVE); } catch { }
        tokenMemoria = null;
    },
};
let tokenMemoria = null;
const tokenAtual = () => sessao.token() || tokenMemoria;

/** Chamado quando a sessão cai (token vencido, usuário desativado). */
let aoPerderSessao = () => { };
export function quandoPerderSessao(fn) { aoPerderSessao = fn; }

async function chamar(metodo, url, corpo) {
    const headers = { Accept: 'application/json' };
    const token = tokenAtual();
    if (token) headers.Authorization = 'Bearer ' + token;
    if (corpo !== undefined) headers['Content-Type'] = 'application/json';

    let r;
    try {
        r = await fetch(url, { method: metodo, headers, body: corpo === undefined ? undefined : JSON.stringify(corpo) });
    } catch {
        throw new Error('Sem conexão com o servidor. Confira a internet e tente de novo.');
    }
    let dados = null;
    try { dados = await r.json(); } catch { }

    if (r.status === 401 && token && !url.startsWith('/api/publico/')) {
        sessao.sair();
        aoPerderSessao(dados?.erro);
    }
    if (!r.ok) {
        const e = new Error(dados?.erro || 'Algo deu errado. Tente de novo.');
        e.status = r.status;
        throw e;
    }
    return dados;
}

export const api = {
    get: url => chamar('GET', url),
    post: (url, corpo = {}) => chamar('POST', url, corpo),
    put: (url, corpo) => chamar('PUT', url, corpo),
};
