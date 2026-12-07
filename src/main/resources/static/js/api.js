// Conversa com o servidor. O token fica no navegador e vai no cabeçalho Authorization.

const CHAVE = 'vantia.token';

// Sessão de suporte da Vantia (aberta pelo Console) fica só na aba dela (sessionStorage) e tem prioridade.
const CHAVE_SUPORTE = 'vantia.token.suporte';

export const sessao = {
    token() {
        try { return sessionStorage.getItem(CHAVE_SUPORTE) || localStorage.getItem(CHAVE); } catch { return null; }
    },
    salvar(token) {
        try { sessionStorage.removeItem(CHAVE_SUPORTE); localStorage.setItem(CHAVE, token); } catch { /* modo privado: vale só nesta aba */ }
        tokenMemoria = token;
    },
    suporte(token) {
        try { sessionStorage.setItem(CHAVE_SUPORTE, token); } catch { }
        tokenMemoria = token;
    },
    sair() {
        try {
            // Saindo do suporte, o login normal desta máquina (se houver) continua intacto.
            if (sessionStorage.getItem(CHAVE_SUPORTE)) sessionStorage.removeItem(CHAVE_SUPORTE);
            else localStorage.removeItem(CHAVE);
        } catch { }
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

/** Envia um arquivo (campo "arquivo") como multipart. */
async function enviarArquivo(url, arquivo) {
    const fd = new FormData();
    fd.append('arquivo', arquivo);
    const headers = {};
    const token = tokenAtual();
    if (token) headers.Authorization = 'Bearer ' + token;
    let r;
    try { r = await fetch(url, { method: 'POST', headers, body: fd }); }
    catch { throw new Error('Sem conexão com o servidor. Confira a internet e tente de novo.'); }
    let dados = null;
    try { dados = await r.json(); } catch { }
    if (r.status === 401 && token) { sessao.sair(); aoPerderSessao(dados?.erro); }
    if (!r.ok) throw new Error(dados?.erro || 'Não foi possível enviar o arquivo.');
    return dados;
}

/** Baixa um arquivo autenticado e entrega ao navegador com o nome dado. */
async function baixar(url, nome) {
    const r = await fetch(url, { headers: { Authorization: 'Bearer ' + tokenAtual() } });
    if (!r.ok) throw new Error('Não foi possível baixar o arquivo.');
    const blob = await r.blob();
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = nome;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

export const api = {
    enviarArquivo,
    baixar,
    get: url => chamar('GET', url),
    post: (url, corpo = {}) => chamar('POST', url, corpo),
    put: (url, corpo) => chamar('PUT', url, corpo),
    del: url => chamar('DELETE', url),
};
