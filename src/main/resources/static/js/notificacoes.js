// Sino de notificações no topo: atividades atrasadas e de hoje, leads novos e clientes fora da
// periodicidade. Atualiza a cada 2 minutos e, se permitido, avisa pelo navegador do que é novo.
import { api } from './api.js';
import { html, montar } from './ui.js';

const ICONE = { ATRASADA: '⏰', HOJE: '📅', LEAD_NOVO: '✨', FORA_PERIODICIDADE: '📞', APROVACAO: '✅', MENSAGEM: '💬' };
const CHAVE_VISTOS = 'vantia.avisados';
let timer = null;

const ler = k => { try { return JSON.parse(localStorage.getItem(k) || '[]'); } catch { return []; } };
const gravar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* sem storage */ } };

export function iniciarSino(botao, painel) {
    let ultimo = null;
    const atualizar = async () => {
        try { ultimo = await api.get('/api/notificacoes'); } catch { return; }
        const n = ultimo.total;
        const selo = botao.querySelector('.sino-num');
        selo.textContent = n > 99 ? '99+' : n;
        selo.hidden = n === 0;
        botao.setAttribute('aria-label', n ? `Notificações: ${n} pendente(s)` : 'Notificações: nada pendente');
        if (!painel.hidden) desenhar();
        avisarNavegador(ultimo.itens);
    };
    const desenhar = () => {
        const r = ultimo;
        const permissao = 'Notification' in window ? Notification.permission : 'indisponivel';
        montar(painel, html`
            <div class="sino-topo"><strong>Notificações</strong>
                ${permissao === 'default' ? html`<button class="botao secundario mini" type="button" data-permitir>Avisar no navegador</button>` : ''}</div>
            ${!r ? html`<p class="suave">Carregando…</p>` : r.itens.length ? html`<ul class="sino-lista">${r.itens.map(i => html`
                <li><a href="${i.link}" class="sino-item ${i.tipo === 'ATRASADA' ? 'alerta' : ''}">
                    <span aria-hidden="true">${ICONE[i.tipo]}</span>
                    <span><strong>${i.titulo}</strong><small>${i.detalhe}</small></span></a></li>`)}</ul>
                ${r.total > r.itens.length ? html`<p class="suave pequeno" style="margin:8px 12px">E mais ${r.total - r.itens.length}. Veja na Agenda.</p>` : ''}`
            : html`<p class="suave" style="padding:12px">Tudo em dia. 🎉</p>`}`);
        painel.querySelector('[data-permitir]')?.addEventListener('click', async () => {
            await Notification.requestPermission();
            desenhar();
            if (ultimo) avisarNavegador(ultimo.itens);
        });
    };
    botao.addEventListener('click', e => {
        e.stopPropagation();
        painel.hidden = !painel.hidden;
        botao.setAttribute('aria-expanded', String(!painel.hidden));
        if (!painel.hidden) { desenhar(); atualizar(); }
    });
    painel.addEventListener('click', e => { if (e.target.closest('a')) painel.hidden = true; });
    document.addEventListener('click', e => { if (!painel.hidden && !painel.contains(e.target) && e.target !== botao) painel.hidden = true; });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && !painel.hidden) { painel.hidden = true; botao.focus(); } });
    window.addEventListener('hashchange', () => { painel.hidden = true; botao.setAttribute('aria-expanded', 'false'); });

    clearInterval(timer);
    timer = setInterval(atualizar, 120000);
    atualizar();
    return atualizar;
}

/** Notificação do sistema só para atividades (atrasadas/hoje) ainda não avisadas. */
function avisarNavegador(itens) {
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    const vistos = new Set(ler(CHAVE_VISTOS));
    const novos = itens.filter(i => (i.tipo === 'ATRASADA' || i.tipo === 'HOJE' || i.tipo === 'LEAD_NOVO' || i.tipo === 'APROVACAO' || i.tipo === 'MENSAGEM') && !vistos.has(i.chave));
    novos.slice(0, 3).forEach(i => {
        try {
            const n = new Notification(i.titulo, { body: i.detalhe, tag: i.chave, icon: '/img/apple-touch-icon-180.png' });
            n.onclick = () => { window.focus(); location.hash = i.link; n.close(); };
        } catch { /* alguns navegadores exigem service worker */ }
    });
    novos.forEach(i => vistos.add(i.chave));
    gravar(CHAVE_VISTOS, [...vistos].slice(-300));
}
