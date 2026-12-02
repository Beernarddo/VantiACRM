// Roteador e casca do app, no formato do Nexo: menu lateral com ícones, título da tela no
// topo, Configurações e crachá do usuário no rodapé do menu. Cada tela fica em js/telas/.
import { api, sessao, quandoPerderSessao } from './api.js';
import { html, seguro, montar, aviso, NOME_PAPEL } from './ui.js';
import { definirPerfil, moduloLigado } from './perfil.js';

const V = '?v=17';
const GESTAO = ['ADMIN', 'GESTOR'];

const svg = d => seguro(`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`);
const ICONE = {
    crm: svg('<path d="M3 21h18"/><path d="M5 21V7l8-4 8 4v14"/><path d="M9 9h1m4 0h1M9 13h1m4 0h1M9 17h1m4 0h1"/>'),
    visao: svg('<rect x="3" y="3" width="7" height="9"/><rect x="14" y="3" width="7" height="5"/><rect x="14" y="12" width="7" height="9"/><rect x="3" y="16" width="7" height="5"/>'),
    pipeline: svg('<line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/>'),
    relacionamento: svg('<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8M8 13h5"/>'),
    agenda: svg('<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>'),
    equipe: svg('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>'),
    portfolio: svg('<path d="M20 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2z"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/>'),
    relatorios: svg('<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>'),
    config: svg('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'),
};

// menu = aparece no menu (na ordem); secao = item marcado nas telas de detalhe; titulo = topo.
const TELAS = {
    'entrar':        { publica: true, mod: './telas/entrar.js' },
    'criar-conta':   { publica: true, mod: './telas/criar-conta.js' },
    'trocar-senha':  { mod: './telas/trocar-senha.js', semCasca: true },
    'crm':           { mod: './telas/crm.js', menu: 'CRM', icone: ICONE.crm, titulo: 'CRM' },
    'visao-geral':   { mod: './telas/visao-geral.js', menu: 'Visão Geral', icone: ICONE.visao, titulo: 'Visão Geral' },
    'pipeline':      { mod: './telas/funil.js', menu: 'Pipeline', icone: ICONE.pipeline, titulo: 'Pipeline' },
    'relacionamento': { mod: './telas/relacionamento.js', menu: 'Relacionamento', icone: ICONE.relacionamento, titulo: 'Relacionamento' },
    'agenda':        { mod: './telas/agenda.js', menu: 'Agenda', icone: ICONE.agenda, titulo: 'Agenda' },
    'equipe':        { mod: './telas/usuarios.js', menu: 'Equipe', icone: ICONE.equipe, titulo: 'Equipe', papeis: GESTAO },
    'relatorios':    { mod: './telas/relatorios.js', menu: 'Relatórios', icone: ICONE.relatorios, titulo: 'Relatórios', papeis: GESTAO },
    'portfolio':     { mod: './telas/portfolio.js', menu: 'Portfólio', icone: ICONE.portfolio, titulo: 'Portfólio' },
    'configuracoes': { mod: './telas/configuracoes.js', titulo: 'Configurações' },
    'proposta':      { mod: './telas/proposta.js', secao: 'pipeline', titulo: 'Proposta' },
    'oportunidades': { mod: './telas/oportunidades.js', secao: 'visao-geral', titulo: 'Oportunidades' },
    'oportunidade':  { mod: './telas/oportunidade.js', secao: 'pipeline', titulo: 'Oportunidade' },
    'organizacao':   { mod: './telas/organizacao.js', secao: 'relacionamento', titulo: 'Relacionamento · Cliente' },
    'contato':       { mod: './telas/contato.js', secao: 'relacionamento', titulo: 'Relacionamento · Contato' },
};
// Endereços antigos continuam funcionando.
const ALIASES = {
    'inicio': 'visao-geral', 'funil': 'pipeline', 'atividades': 'agenda', 'organizacoes': 'relacionamento/carteira',
    'contatos': 'relacionamento/contatos', 'usuarios': 'equipe', 'empresa': 'configuracoes', 'conta': 'configuracoes/perfil',
};
const INICIAL = 'visao-geral';

const raiz = document.getElementById('raiz');
const estado = { eu: null };

/** "#/oportunidade/12" -> ["oportunidade", "12"]. */
const partes = () => location.hash.replace(/^#\/?/, '').split('?')[0].split('/').filter(Boolean);
const rotaAtual = () => partes()[0] || INICIAL;
const ir = rota => { if (location.hash.replace(/^#\/?/, '') === rota) desenhar(); else location.hash = '#/' + rota; };
// Módulo desligado na Personalização some do menu e não abre (rota = chave do módulo).
const pode = (tela, eu, rota) => (!tela.papeis || tela.papeis.includes(eu.usuario.papel)) && (!rota || moduloLigado(rota));
const iniciais = nome => String(nome || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase();

async function carregarEu() {
    estado.eu = await api.get('/api/eu');
    definirPerfil(estado.eu.empresa?.personalizacao);
    return estado.eu;
}

function sair(motivo) {
    sessao.sair();
    estado.eu = null;
    document.getElementById('avisos').replaceChildren();
    if (motivo) aviso(motivo, 'erro');
    ir('entrar');
}
quandoPerderSessao(motivo => sair(motivo || 'Sua sessão terminou. Entre de novo.'));

const ctx = {
    get eu() { return estado.eu; },
    params: [],
    ir,
    sair,
    /** Depois de login/cadastro: guarda o token e entra. */
    async entrou(sessaoNova) {
        sessao.salvar(sessaoNova.token);
        await carregarEu();
        ir(sessaoNova.trocarSenha ? 'trocar-senha' : INICIAL);
    },
    /** Relê o usuário/empresa (ex.: depois de renomear) e, se pedido, redesenha a tela. */
    async recarregarEu(redesenhar = true) {
        await carregarEu();
        if (!redesenhar) return;
        desenharCasca();
        await desenhar();
    },
};

let desenhando = 0;
async function desenhar() {
    const minhaVez = ++desenhando;
    const rota = rotaAtual();
    if (ALIASES[rota]) {
        const resto = partes().slice(1).join('/');
        location.replace('#/' + ALIASES[rota] + (resto ? '/' + resto : ''));
        return;
    }
    const tela = TELAS[rota];
    const logado = !!sessao.token();

    if (!tela) return ir(logado ? INICIAL : 'entrar');
    if (!logado && !tela.publica) return ir('entrar');
    if (logado && tela.publica) return ir(INICIAL);

    if (logado && !estado.eu) {
        try { await carregarEu(); } catch (e) {
            if (!sessao.token()) return; // a sessão caiu: quandoPerderSessao já redirecionou
            montar(raiz, html`<div class="carregando">${e.message} <button class="link" onclick="location.reload()">Tentar de novo</button></div>`);
            return;
        }
        if (minhaVez !== desenhando) return;
    }
    if (estado.eu?.usuario.trocarSenha && rota !== 'trocar-senha') return ir('trocar-senha');
    if (estado.eu && !pode(tela, estado.eu, rota)) return ir(INICIAL);

    ctx.params = partes().slice(1);
    let alvo = raiz;
    if (logado && !tela.semCasca) {
        if (!raiz.querySelector('.app')) desenharCasca();
        marcarMenu(tela.secao || rota);
        raiz.querySelector('[data-titulo]').textContent = tela.titulo || '';
        document.title = (tela.titulo ? tela.titulo + ' · ' : '') + 'Vantia CRM';
        alvo = raiz.querySelector('#tela');
    }
    montar(alvo, html`<div class="carregando">Carregando…</div>`);
    try {
        const mod = await import(tela.mod + V);
        if (minhaVez !== desenhando) return;
        await mod.tela(alvo, ctx);
        if (alvo !== raiz) alvo.focus({ preventScroll: true });
    } catch (e) {
        if (minhaVez !== desenhando) return;
        console.error(e);
        montar(alvo, html`<div class="carregando">${e.message || 'Não foi possível abrir esta tela.'}</div>`);
    }
}

function desenharCasca() {
    const eu = estado.eu;
    if (!eu) return;
    const itens = Object.entries(TELAS).filter(([r, t]) => t.menu && pode(t, eu, r));
    montar(raiz, html`
        <div class="app">
            <aside class="lateral" aria-label="Menu">
                <div class="nome"><img src="/img/simbolo-negativo.svg" alt=""> Vantia <span>CRM</span></div>
                <nav>
                    ${itens.map(([rota, t]) => html`<a href="#/${rota}" data-rota="${rota}">${t.icone}<span>${t.menu}</span></a>`)}
                </nav>
                <div class="nav-rodape">
                    <a href="#/configuracoes" data-rota="configuracoes">${ICONE.config}<span>Configurações</span></a>
                    <div class="cracha">
                        <span class="avatar grande" aria-hidden="true">${iniciais(eu.usuario.nome)}</span>
                        <div class="cracha-txt">
                            <strong>${eu.usuario.nome}</strong>
                            <small>${NOME_PAPEL[eu.usuario.papel]} · ${eu.empresa.nome}</small>
                        </div>
                    </div>
                </div>
            </aside>
            <div class="principal">
                <header class="topo">
                    <button class="botao secundario mini abrir-menu" type="button" aria-label="Abrir menu">Menu</button>
                    <h1 class="topo-titulo" data-titulo></h1>
                    <div class="quem">
                        <div class="sino-caixa">
                            <button class="sino" type="button" aria-haspopup="true" aria-expanded="false" aria-label="Notificações" data-sino>
                                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>
                                <span class="sino-num" hidden>0</span>
                            </button>
                            <div class="sino-painel" hidden data-sino-painel></div>
                        </div>
                        <span class="topo-nome">${eu.usuario.nome}</span>
                        <span class="selo papel-selo">${NOME_PAPEL[eu.usuario.papel]}</span>
                        <button class="botao secundario mini" type="button" data-sair>Sair</button>
                    </div>
                </header>
                <main id="tela" class="conteudo" tabindex="-1"></main>
            </div>
        </div>`);
    const app = raiz.querySelector('.app');
    raiz.querySelector('[data-sair]').addEventListener('click', () => sair());
    import('./notificacoes.js' + V).then(m => { atualizarSino = m.iniciarSino(raiz.querySelector('[data-sino]'), raiz.querySelector('[data-sino-painel]')); }).catch(() => {});
    raiz.querySelector('.abrir-menu').addEventListener('click', () => app.classList.toggle('menu-aberto'));
    app.addEventListener('click', e => {
        if (e.target.closest('.lateral a') || e.target === app) app.classList.remove('menu-aberto');
    });
    const t = TELAS[rotaAtual()];
    marcarMenu(t?.secao || rotaAtual());
}

function marcarMenu(rota) {
    raiz.querySelectorAll('.lateral a[data-rota]').forEach(a => {
        const ativo = a.dataset.rota === rota;
        a.classList.toggle('ativo', ativo);
        if (ativo) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
}

let atualizarSino = null;
let ultimaAtualizacaoSino = 0;
window.addEventListener('hashchange', () => {
    // Depois de concluir/registrar algo, o número do sino acompanha (no máximo a cada 15 s).
    if (atualizarSino && Date.now() - ultimaAtualizacaoSino > 15000) { ultimaAtualizacaoSino = Date.now(); atualizarSino(); }
});
window.addEventListener('hashchange', desenhar);
desenhar();
