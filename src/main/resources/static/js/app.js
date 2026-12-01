// Roteador e casca do app (menu lateral + topo). Cada tela fica em js/telas/.
import { api, sessao, quandoPerderSessao } from './api.js';
import { html, montar, aviso, NOME_PAPEL, primeiroNome } from './ui.js';

const V = '?v=1';
const TELAS = {
    'entrar':       { publica: true, mod: './telas/entrar.js' },
    'criar-conta':  { publica: true, mod: './telas/criar-conta.js' },
    'trocar-senha': { mod: './telas/trocar-senha.js', semCasca: true },
    'inicio':       { mod: './telas/inicio.js', menu: 'Início' },
    'usuarios':     { mod: './telas/usuarios.js', menu: 'Usuários', papeis: ['ADMIN', 'GESTOR'] },
    'empresa':      { mod: './telas/empresa.js', menu: 'Empresa', papeis: ['ADMIN'] },
    'conta':        { mod: './telas/conta.js', menu: 'Minha conta' },
};

const raiz = document.getElementById('raiz');
const estado = { eu: null };

const rotaAtual = () => (location.hash.replace(/^#\/?/, '').split('?')[0] || 'inicio');
const ir = rota => { if (rotaAtual() === rota) desenhar(); else location.hash = '#/' + rota; };
const pode = (tela, eu) => !tela.papeis || tela.papeis.includes(eu.usuario.papel);

async function carregarEu() {
    estado.eu = await api.get('/api/eu');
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
    ir,
    sair,
    /** Depois de login/cadastro: guarda o token e entra. */
    async entrou(sessaoNova) {
        sessao.salvar(sessaoNova.token);
        await carregarEu();
        ir(sessaoNova.trocarSenha ? 'trocar-senha' : 'inicio');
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
    let rota = rotaAtual();
    let tela = TELAS[rota];
    const logado = !!sessao.token();

    if (!tela) return ir(logado ? 'inicio' : 'entrar');
    if (!logado && !tela.publica) return ir('entrar');
    if (logado && tela.publica) return ir('inicio');

    if (logado && !estado.eu) {
        try { await carregarEu(); } catch (e) {
            if (!sessao.token()) return; // a sessão caiu: quandoPerderSessao já redirecionou
            montar(raiz, html`<div class="carregando">${e.message} <button class="link" onclick="location.reload()">Tentar de novo</button></div>`);
            return;
        }
        if (minhaVez !== desenhando) return;
    }
    if (estado.eu?.usuario.trocarSenha && rota !== 'trocar-senha') return ir('trocar-senha');
    if (estado.eu && !pode(tela, estado.eu)) return ir('inicio');

    let alvo = raiz;
    if (logado && !tela.semCasca) {
        if (!raiz.querySelector('.app')) desenharCasca();
        marcarMenu(rota);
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
    const itens = Object.entries(TELAS).filter(([, t]) => t.menu && pode(t, eu));
    montar(raiz, html`
        <div class="app">
            <aside class="lateral" aria-label="Menu">
                <div class="nome"><img src="/img/simbolo-negativo.svg" alt=""> Vantia <span>CRM</span></div>
                <nav>${itens.map(([rota, t]) => html`<a href="#/${rota}" data-rota="${rota}">${t.menu}</a>`)}</nav>
                <div class="empresa">Empresa<strong>${eu.empresa.nome}</strong></div>
            </aside>
            <div>
                <header class="topo">
                    <button class="botao secundario mini abrir-menu" type="button" aria-label="Abrir menu">Menu</button>
                    <div class="quem">
                        <div>
                            <div>${primeiroNome(eu.usuario.nome)}</div>
                            <div class="papel">${NOME_PAPEL[eu.usuario.papel]}</div>
                        </div>
                        <button class="botao secundario mini" type="button" data-sair>Sair</button>
                    </div>
                </header>
                <main id="tela" class="conteudo" tabindex="-1"></main>
            </div>
        </div>`);
    const app = raiz.querySelector('.app');
    raiz.querySelector('[data-sair]').addEventListener('click', () => sair());
    raiz.querySelector('.abrir-menu').addEventListener('click', () => app.classList.toggle('menu-aberto'));
    app.addEventListener('click', e => {
        if (e.target.closest('.lateral nav a') || e.target === app) app.classList.remove('menu-aberto');
    });
    marcarMenu(rotaAtual());
}

function marcarMenu(rota) {
    raiz.querySelectorAll('.lateral nav a').forEach(a => {
        const ativo = a.dataset.rota === rota;
        a.classList.toggle('ativo', ativo);
        if (ativo) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
}

window.addEventListener('hashchange', desenhar);
desenhar();
