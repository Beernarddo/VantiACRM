// Utilitários de tela. Todo texto vindo do servidor passa por html`` (escapado).

const ESCAPE = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ESCAPE[c]);

/** Marca um trecho como HTML já seguro (não escapa). */
export const seguro = s => ({ __seguro: String(s) });

/** Template que escapa cada valor interpolado. Arrays são juntados; seguro() passa direto. */
export function html(partes, ...valores) {
    let out = '';
    partes.forEach((p, i) => {
        out += p;
        if (i < valores.length) out += emHtml(valores[i]);
    });
    return seguro(out);
}
function emHtml(v) {
    if (v == null || v === false) return '';
    if (Array.isArray(v)) return v.map(emHtml).join('');
    if (typeof v === 'object' && '__seguro' in v) return v.__seguro;
    return esc(v);
}

export function montar(el, conteudo) {
    el.innerHTML = conteudo.__seguro ?? esc(conteudo);
    return el;
}

export function aviso(msg, tipo = 'ok') {
    const caixa = document.getElementById('avisos');
    const a = document.createElement('div');
    a.className = 'aviso' + (tipo === 'erro' ? ' erro' : '');
    a.textContent = msg;
    caixa.appendChild(a);
    while (caixa.children.length > 3) caixa.firstElementChild.remove();
    setTimeout(() => a.remove(), tipo === 'erro' ? 6000 : 3500);
}

/** Lê um <form> como objeto { name: valor }. */
export function lerForm(form) {
    return Object.fromEntries(new FormData(form).entries());
}

/**
 * Liga um formulário a uma ação assíncrona: desabilita o botão, mostra o erro
 * na caixa .erro-form e só chama "depois" se der certo.
 */
export function aoEnviar(form, acao) {
    form.addEventListener('submit', async ev => {
        ev.preventDefault();
        const botao = form.querySelector('button[type=submit]');
        const erro = form.querySelector('.erro-form');
        if (erro) erro.textContent = '';
        if (botao) botao.disabled = true;
        try {
            await acao(lerForm(form));
        } catch (e) {
            if (erro) erro.textContent = e.message; else aviso(e.message, 'erro');
        } finally {
            if (botao && botao.isConnected) botao.disabled = false;
        }
    });
}

/** Abre um modal. Retorna { el, fechar }. Esc ou clique fora fecham. */
export function modal(conteudo) {
    const fundo = document.createElement('div');
    fundo.className = 'fundo-modal';
    fundo.innerHTML = `<div class="modal" role="dialog" aria-modal="true">${conteudo.__seguro}</div>`;
    const anterior = document.activeElement;
    const fechar = () => {
        fundo.remove();
        document.removeEventListener('keydown', tecla);
        anterior?.focus?.();
    };
    const tecla = e => { if (e.key === 'Escape') fechar(); };
    fundo.addEventListener('mousedown', e => { if (e.target === fundo) fechar(); });
    fundo.querySelectorAll('[data-fechar]').forEach(b => b.addEventListener('click', fechar));
    document.addEventListener('keydown', tecla);
    document.body.appendChild(fundo);
    fundo.querySelector('input, select, button')?.focus();
    return { el: fundo, fechar };
}

export function dataHora(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('pt-BR') + ' ' + d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
}

// ---------- tema (claro / escuro / automático pelo sistema) ----------
export const TEMAS = { claro: 'Claro', escuro: 'Escuro', auto: 'Automático (do sistema)' };
const CHAVE_TEMA = 'vantia.tema';

export function temaAtual() {
    try { return localStorage.getItem(CHAVE_TEMA) || 'claro'; } catch { return 'claro'; }
}

/** Aplica e guarda o tema. O mesmo código roda no <head> do index.html para não piscar. */
export function aplicarTema(tema) {
    const raiz = document.documentElement;
    raiz.removeAttribute('data-tema');
    raiz.removeAttribute('data-tema-auto');
    if (tema === 'escuro') raiz.dataset.tema = 'escuro';
    else if (tema === 'auto') raiz.setAttribute('data-tema-auto', '');
    try { localStorage.setItem(CHAVE_TEMA, tema); } catch { /* sem armazenamento: vale só agora */ }
}

export const NOME_PAPEL ={ ADMIN: 'Administrador', GESTOR: 'Gestor', VENDEDOR: 'Vendedor' };

export function primeiroNome(nome) {
    return String(nome || '').trim().split(/\s+/)[0];
}
