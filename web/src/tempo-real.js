// Tempo real: uma conexão WebSocket (/ws) por aba, reaberta sozinha se cair.
//
//   import { aoEvento } from '@/tempo-real.js';
//   const parar = aoEvento('chat.mensagem', ev => { ... ev.dados ... });   // aceita curinga: 'oportunidade.*'
//   onUnmounted(parar);
//
// A conexão abre quando alguém chama aoEvento() ou conectar() com sessão ativa, e fecha em desconectar() (ao sair).
import { sessao } from './api.js';

const ouvintes = new Set();   // { padrao: RegExp, fn }
let ws = null;
let ultimoEvento = null;      // id do último evento recebido: ao reconectar, pede o que perdeu
let tentativas = 0;
let relogioPing = null;
let relogioVolta = null;
let querConectado = false;

const emRegExp = padrao => new RegExp('^' + padrao.split('*').map(p => p.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');

function endereco() {
    return (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
}

function abrir() {
    const token = sessao.token();
    if (!querConectado || !token || ws) return;
    const s = ws = new WebSocket(endereco());
    s.onopen = () => {
        s.send(JSON.stringify({ tipo: 'entrar', token, ...(ultimoEvento != null ? { desde: ultimoEvento } : {}) }));
        clearInterval(relogioPing);
        relogioPing = setInterval(() => { if (s.readyState === 1) s.send('{"tipo":"ping"}'); }, 30000);
    };
    s.onmessage = e => {
        let m;
        try { m = JSON.parse(e.data); } catch { return; }
        if (m.tipo === 'pronto') {
            tentativas = 0;
            if (ultimoEvento == null) ultimoEvento = m.ultimoEvento;
        } else if (m.tipo === 'evento') {
            if (m.id > (ultimoEvento ?? 0)) ultimoEvento = m.id;
            for (const o of [...ouvintes]) {
                if (o.padrao.test(m.evento)) { try { o.fn(m); } catch (err) { console.error(err); } }
            }
        }
    };
    s.onclose = e => {
        if (ws === s) ws = null;
        clearInterval(relogioPing);
        // 4401 = sessão inválida: não insiste (a próxima chamada da API cuida de mandar para o login).
        if (!querConectado || e.code === 4401) return;
        clearTimeout(relogioVolta);
        relogioVolta = setTimeout(abrir, Math.min(30000, 1000 * 2 ** tentativas++));
    };
    s.onerror = () => { try { s.close(); } catch { } };
}

export function conectar() {
    querConectado = true;
    abrir();
}

export function desconectar() {
    querConectado = false;
    ultimoEvento = null;
    clearTimeout(relogioVolta);
    clearInterval(relogioPing);
    try { ws?.close(); } catch { }
    ws = null;
}

/** Ouve eventos cujo nome casa com o padrão. Devolve a função que para de ouvir. */
export function aoEvento(padrao, fn) {
    const o = { padrao: emRegExp(padrao), fn };
    ouvintes.add(o);
    if (sessao.token()) conectar();
    return () => ouvintes.delete(o);
}

// Voltou para a aba ou a internet voltou: reconecta na hora em vez de esperar o relógio.
window.addEventListener('online', abrir);
document.addEventListener('visibilitychange', () => { if (!document.hidden) abrir(); });
