// Console Vantia: só a equipe da Vantia. Login próprio, painel da carteira (receita, testes, contas em risco),
// contas dos clientes (saúde, implantação, teste grátis, histórico), planos/preços e "Configurar" (suporte).
import { html, seguro, montar, aviso, aoEnviar, modal, dataHora } from '/js/ui.js';

const CHAVE = 'vantia.console.token';
const raiz = document.getElementById('raiz');
const token = () => { try { return localStorage.getItem(CHAVE); } catch { return null; } };
const guardar = t => { try { if (t) localStorage.setItem(CHAVE, t); else localStorage.removeItem(CHAVE); } catch { } };

async function api(metodo, url, corpo) {
    const h = { Accept: 'application/json' };
    if (token()) h.Authorization = 'Bearer ' + token();
    if (corpo !== undefined) h['Content-Type'] = 'application/json';
    let r;
    try { r = await fetch('/api/console' + url, { method: metodo, headers: h, body: corpo === undefined ? undefined : JSON.stringify(corpo) }); }
    catch { throw new Error('Sem conexão com o servidor.'); }
    let d = null;
    try { d = await r.json(); } catch { }
    if (r.status === 401 && !url.startsWith('/publico/')) { guardar(null); entrar(); throw new Error(d?.erro || 'Entre de novo.'); }
    if (!r.ok) throw new Error(d?.erro || 'Algo deu errado.');
    return d;
}
const get = u => api('GET', u), post = (u, c = {}) => api('POST', u, c), put = (u, c) => api('PUT', u, c);

const svg = d => seguro(`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`);
const ICONE = {
    painel: svg('<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>'),
    contas: svg('<path d="M3 21h18"/><path d="M5 21V7l8-4 8 4v14"/><path d="M9 9h1m4 0h1M9 13h1m4 0h1"/>'),
    planos: svg('<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M8 15h3"/>'),
    equipe: svg('<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/>'),
    conta: svg('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'),
};
const TELAS = {
    painel: ['Painel', ICONE.painel], contas: ['Contas dos clientes', ICONE.contas], planos: ['Planos e preços', ICONE.planos],
    equipe: ['Equipe Vantia', ICONE.equipe], conta: ['Minha conta', ICONE.conta],
};
let eu = null;
let modulos = [];

// ---------- formatação ----------

const BRL = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const reais = v => v == null ? '—' : BRL.format(Number(v));
const dia = iso => iso ? new Date(iso + (iso.length === 10 ? 'T12:00:00' : '')).toLocaleDateString('pt-BR') : '—';
const diasAte = iso => Math.round((new Date(iso + 'T12:00:00') - new Date(new Date().toDateString() + ' 12:00')) / 86400000);
const numero = s => { const t = String(s ?? '').trim().replace(/\s|R\$/g, ''); if (!t) return null; const n = Number(t.includes(',') ? t.replace(/\./g, '').replace(',', '.') : t); return Number.isFinite(n) ? n : NaN; };
const valorCampo = v => v == null ? '' : String(v).replace('.', ',');

const NIVEL = {
    BOA: ['verde', 'Saudável'], ATENCAO: ['ambar', 'Atenção'], RISCO: ['vermelho', 'Em risco'], SUSPENSA: ['cinza', 'Suspensa'],
};
const seloSaude = s => { const [c, n] = NIVEL[s.nivel] || ['cinza', s.nivel]; return html`<span class="selo ${c}">${n}</span>`; };
const progresso = (feitos, total) => html`<div class="progresso" role="img" aria-label="${feitos} de ${total} passos">
    <span style="width:${total ? Math.round(feitos * 100 / total) : 0}%"></span></div><span class="pequeno suave">${feitos} de ${total} passos</span>`;
const situacao = c => !c.ativa ? html`<span class="selo vermelho">Suspensa</span>`
    : c.testeAte ? html`<span class="selo azul">Teste até ${dia(c.testeAte)}</span>` : html`<span class="selo verde">Pagante</span>`;

function confirmar(titulo, texto, botao, perigo) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`<h2>${titulo}</h2><p>${texto}</p>
            <div class="botoes"><button class="botao secundario" type="button" data-nao>Cancelar</button>
            <button class="botao ${perigo ? 'perigo' : ''}" type="button" data-sim>${botao}</button></div>`);
        el.querySelector('[data-nao]').addEventListener('click', () => { fechar(); resolve(false); });
        el.querySelector('[data-sim]').addEventListener('click', () => { fechar(); resolve(true); });
    });
}

function mostrarSenha(titulo, nome, email, senha, endereco) {
    const { el } = modal(html`<h2>${titulo}</h2>
        <p>Passe estes dados para <strong>${nome}</strong>. A senha aparece só agora.</p>
        <div class="pequeno suave">E-mail</div><div style="margin-bottom:8px"><strong>${email}</strong></div>
        <div class="pequeno suave">Senha provisória</div><div class="senha-mostrada">${senha}</div>
        <p class="pequeno suave">No primeiro acesso o sistema pede para criar uma senha nova.</p>
        <div class="botoes"><button class="botao secundario" type="button" data-copiar>Copiar</button><button class="botao" type="button" data-fechar>Pronto</button></div>`);
    el.querySelector('[data-copiar]').addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(`Endereço: ${endereco}\nE-mail: ${email}\nSenha provisória: ${senha}`); aviso('Copiado.'); } catch { }
    });
}

// ---------- login ----------

function moldura(conteudo) {
    return html`<div class="publico"><section class="publico-marca">
        <div class="nome"><img src="/img/simbolo-negativo.svg" alt=""> Vantia <span>Console</span></div>
        <div><h1>Área da <em>equipe Vantia</em>.</h1><p>Contas dos clientes, planos, módulos liberados e suporte. Clientes não têm acesso a esta página.</p></div>
        <div class="pequeno" style="color:#A7ADB8">Vantia Tech</div></section>
        <section class="publico-form"><div class="caixa">${conteudo}</div></section></div>`;
}

function entrar() {
    montar(raiz, moldura(html`<h1>Entrar no Console</h1>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="email">E-mail</label><input id="email" name="email" type="email" autocomplete="username" required></div>
            <div class="campo"><label for="senha">Senha</label><input id="senha" name="senha" type="password" autocomplete="current-password" required></div>
            <button class="botao largo" type="submit">Entrar</button></form>`));
    raiz.querySelector('#email').focus();
    aoEnviar(raiz.querySelector('form'), async d => passo(await post('/publico/entrar', d)));
}

function passo(r) {
    if (r.token) { guardar(r.token); return iniciar(r.trocarSenha); }
    const configurando = !!r.configurar;
    montar(raiz, moldura(html`<h1>${configurando ? 'Configure a verificação em duas etapas' : 'Verificação em duas etapas'}</h1>
        ${configurando ? html`<p class="suave">No Console ela é obrigatória. Leia o QR code com o app autenticador do celular
            (Google Authenticator, Microsoft Authenticator, Authy…) e digite o código.</p>
            <div class="qr-2fa" style="margin:0 auto 8px">${seguro(r.qrSvg)}</div>
            <p class="pequeno suave" style="text-align:center">Sem câmera? Chave: <span class="segredo-2fa">${r.segredo}</span></p>`
            : html`<p class="suave">Digite o código de 6 números do app autenticador.</p>`}
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="codigo">Código</label><input id="codigo" name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required></div>
            <button class="botao largo" type="submit">Confirmar</button></form>
        <p class="rodape"><a href="#" data-voltar>Voltar</a></p>`));
    raiz.querySelector('#codigo').focus();
    raiz.querySelector('[data-voltar]').addEventListener('click', e => { e.preventDefault(); entrar(); });
    aoEnviar(raiz.querySelector('form'), async d => passo(await post(configurando ? '/publico/configurar-2fa' : '/publico/codigo',
        { desafio: r.configurar || r.desafio, codigo: d.codigo })));
}

// ---------- casca ----------

async function iniciar(trocarSenha) {
    try { [eu, modulos] = await Promise.all([get('/eu'), get('/modulos')]); } catch { return; }
    montar(raiz, html`<div class="app">
        <aside class="lateral" aria-label="Menu">
            <div class="nome"><img src="/img/simbolo.svg" alt=""> Vantia <span>Console</span></div>
            <nav>${Object.entries(TELAS).map(([k, [n, i]]) => html`<a href="#/${k}" data-rota="${k}">${i}<span>${n}</span></a>`)}</nav>
            <div class="nav-rodape"><div class="cracha"><span class="avatar grande" aria-hidden="true">${eu.nome.split(' ').slice(0, 2).map(p => p[0]).join('').toUpperCase()}</span>
                <div class="cracha-txt"><strong>${eu.nome}</strong><small>Equipe Vantia</small></div></div></div>
        </aside>
        <div class="principal">
            <header class="topo"><button class="abrir-menu" type="button" aria-label="Menu" aria-expanded="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
                <h1 class="topo-titulo" data-titulo></h1>
                <div class="quem"><span class="selo">Console Vantia</span><button class="botao secundario mini" type="button" data-sair>Sair</button></div></header>
            <main id="tela" class="conteudo" tabindex="-1"></main>
        </div></div>`);
    const app = raiz.querySelector('.app');
    raiz.querySelector('[data-sair]').addEventListener('click', () => { guardar(null); location.hash = ''; entrar(); });
    raiz.querySelector('.abrir-menu').addEventListener('click', () => app.classList.toggle('menu-aberto'));
    app.addEventListener('click', e => { if (e.target.closest('.lateral a') || e.target === app) app.classList.remove('menu-aberto'); });
    if (trocarSenha || eu.trocarSenha) { location.hash = '#/conta'; aviso('Crie uma senha sua antes de continuar.'); }
    desenhar();
}

async function desenhar() {
    if (!token()) return entrar();
    if (!raiz.querySelector('.app')) return iniciar();
    const partes = location.hash.replace(/^#\/?/, '').split('/');
    const r = TELAS[partes[0]] ? partes[0] : 'painel';
    raiz.querySelectorAll('.lateral a').forEach(a => a.classList.toggle('ativo', a.dataset.rota === r));
    raiz.querySelector('[data-titulo]').textContent = TELAS[r][0];
    document.title = TELAS[r][0] + ' · Console Vantia';
    const el = raiz.querySelector('#tela');
    montar(el, html`<div class="carregando">Carregando…</div>`);
    try {
        if (r === 'contas' && partes[1]) await detalhe(el, Number(partes[1]));
        else await ({ painel, contas, planos, equipe, conta })[r](el);
    } catch (e) { montar(el, html`<div class="carregando">${e.message}</div>`); }
}
window.addEventListener('hashchange', desenhar);

const nomeModulo = k => modulos.find(m => m.chave === k)?.nome || k;
const chips = ks => ks.length ? html`${ks.map(k => html`<span class="selo">${nomeModulo(k)}</span> `)}` : html`<span class="suave pequeno">só a base</span>`;

// ---------- painel ----------

async function painel(el) {
    const p = await get('/painel');
    const linhaConta = (c, extra) => html`<li><a href="#/contas/${c.id}"><strong>${c.nome}</strong></a> ${extra}
        <div class="suave pequeno">${c.plano || 'sem plano'} · ${c.ultimoAcesso ? 'último acesso ' + dataHora(c.ultimoAcesso) : 'ninguém entrou ainda'}</div></li>`;
    const maior = Math.max(1, ...p.porPlano.map(x => Number(x.receita)));
    montar(el, html`
        <div class="cabecalho"><div><h1>Painel da carteira</h1>
            <p class="suave">Receita, testes grátis e as contas que precisam de você. Clique numa conta para ver uso, implantação e histórico.</p></div>
            <a class="botao" href="#/contas">Ver todas as contas</a></div>
        <div class="indicadores">
            <div class="cartao indicador"><div class="rotulo-ind">Receita mensal</div><div class="valor">${reais(p.receitaMensal)}</div>
                <div class="detalhe">${p.pagantes} pagante(s) · ticket médio ${reais(p.ticketMedio)}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Em teste grátis</div><div class="valor">${p.emTeste}</div>
                <div class="detalhe">${reais(p.receitaEmTeste)}/mês se todos fecharem</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Últimos 30 dias</div><div class="valor">${p.novas30dias} nova(s)</div>
                <div class="detalhe">convertidas: ${p.convertidas30dias} · testes que acabaram sem fechar: ${p.testesEncerrados30dias}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Usaram na semana</div><div class="valor">${p.usaram7dias} de ${p.ativas}</div>
                <div class="detalhe">${p.suspensas} suspensa(s)</div></div>
        </div>
        ${p.semPreco ? html`<div class="alerta-conta">💲 ${p.semPreco} conta(s) pagante(s) sem valor: defina o preço dos planos em
            <a href="#/planos">Planos e preços</a> ou um valor combinado na conta, para a receita ficar certa.</div>` : ''}
        <div class="grade-2 secoes">
            <section class="cartao"><h2>Precisam de você</h2>
                ${p.emRisco.length || p.atencao.length ? html`<ul class="lista-contas">
                    ${p.emRisco.map(c => linhaConta(c, html`<span class="selo vermelho">Em risco</span><div class="pequeno">${c.saude.motivos.join(' · ')}</div>`))}
                    ${p.atencao.map(c => linhaConta(c, html`<span class="selo ambar">Atenção</span><div class="pequeno">${c.saude.motivos.join(' · ')}</div>`))}
                </ul>` : html`<div class="vazio"><strong>Tudo em ordem</strong>Nenhuma conta parada, travada ou com erro.</div>`}
            </section>
            <section class="cartao"><h2>Testes grátis</h2>
                ${p.testesAcabando.length ? html`<ul class="lista-contas">${p.testesAcabando.map(c => {
                    const n = diasAte(c.testeAte);
                    return linhaConta(c, html`<span class="selo ${n <= 3 ? 'ambar' : 'azul'}">${n < 0 ? 'acabou' : n === 0 ? 'acaba hoje' : 'faltam ' + n + ' dia(s)'}</span>
                        <div class="pequeno">Implantação: ${c.saude.passosFeitos} de ${c.saude.passosTotal} · ${reais(c.valorMensal)}/mês</div>`);
                })}</ul>` : html`<div class="vazio"><strong>Nenhuma conta em teste</strong>Crie uma conta com teste grátis em "Contas dos clientes".</div>`}
            </section>
        </div>
        <section class="cartao"><h2>Receita por plano</h2>
            ${p.porPlano.length ? html`<div class="barras">${p.porPlano.map(x => html`
                <div class="barra-linha"><span>${x.plano}</span>
                    <div class="trilho"><div class="preenchido" style="width:${Math.round(Number(x.receita) * 100 / maior)}%"></div></div>
                    <span class="rotulo-barra">${reais(x.receita)} · ${x.contas} conta(s)</span></div>`)}</div>`
                : html`<div class="vazio"><strong>Nenhum cliente pagante ainda</strong></div>`}
        </section>`);
}

// ---------- contas ----------

const filtro = { q: '', situacao: '' };
const SITUACOES = [['', 'Todas'], ['pagantes', 'Pagantes'], ['teste', 'Em teste'], ['risco', 'Precisam de atenção'], ['suspensas', 'Suspensas']];

async function contas(el) {
    const qs = new URLSearchParams();
    if (filtro.q) qs.set('q', filtro.q);
    if (filtro.situacao) qs.set('situacao', filtro.situacao);
    const [r, planosLista] = await Promise.all([get('/contas' + (qs.toString() ? '?' + qs : '')), get('/planos')]);
    montar(el, html`
        <div class="cabecalho"><div><h1>Contas dos clientes</h1>
            <p class="suave">Saúde, implantação, plano e valor de cada cliente. "Editar" muda plano, módulos, limite de usuários e valor. Clique no nome para ver tudo da conta.
                "Configurar" abre o CRM do cliente numa aba de suporte (1 hora, fica no histórico).</p></div>
            <button class="botao" type="button" data-nova>Nova conta</button></div>
        <div class="cartao">
            <div class="chips" role="group" aria-label="Situação">${SITUACOES.map(([k, n]) => html`
                <button class="chip ${filtro.situacao === k ? 'ativo' : ''}" type="button" data-situacao="${k}" aria-pressed="${filtro.situacao === k}">${n}</button>`)}</div>
            <form class="filtros-linha" data-busca role="search"><input name="q" value="${filtro.q}" placeholder="Buscar por empresa, CNPJ ou e-mail" aria-label="Buscar">
                <button class="botao secundario" type="submit">Buscar</button></form>
            ${r.lista.length ? html`<div class="tabela-rolagem"><table class="tabela-dados tabela-contas">
                <thead><tr><th>Empresa</th><th>Plano e valor</th><th>Saúde</th><th>Implantação</th><th>Situação</th><th></th></tr></thead>
                <tbody>${r.lista.map(c => html`<tr>
                    <td><a href="#/contas/${c.id}"><strong>${c.nome}</strong></a><div class="suave pequeno">${c.segmentoNome || ''} · desde ${dia(c.criadoEm.slice(0, 10))}</div>
                        <div class="suave pequeno">${c.admin || '—'} · ${c.adminEmail || ''}</div></td>
                    <td><strong>${c.plano || 'sem plano'}</strong>${c.extras.length ? html`<div class="pequeno">+ ${c.extras.map(nomeModulo).join(', ')}</div>` : ''}
                        <div class="pequeno">${reais(c.valorMensal)}/mês${c.valorCombinado != null ? ' (combinado)' : ''}</div></td>
                    <td>${seloSaude(c.saude)}<div class="suave pequeno">${c.saude.motivos[0] || (c.ultimoAcesso ? 'último acesso ' + dataHora(c.ultimoAcesso) : '')}</div>
                        <div class="suave pequeno">${c.saude.usuariosAtivos7} de ${c.usuarios} usuário(s) na semana</div></td>
                    <td>${progresso(c.saude.passosFeitos, c.saude.passosTotal)}</td>
                    <td>${situacao(c)}${!c.ativa ? html`<div class="suave pequeno">${c.bloqueioMotivo || ''}</div>` : ''}</td>
                    <td><div class="acoes">
                        <button class="botao mini" type="button" data-editar-conta="${c.id}">Editar</button>
                        <button class="botao secundario mini" type="button" data-configurar="${c.id}">Configurar</button>
                        <a class="botao secundario mini" href="#/contas/${c.id}">Abrir</a>
                    </div></td></tr>`)}</tbody></table></div>`
                : html`<div class="vazio"><strong>Nenhuma conta encontrada</strong>${filtro.q || filtro.situacao ? 'Mude a busca ou o filtro.' : 'Crie a conta de um cliente.'}</div>`}
        </div>`);
    aoEnviar(el.querySelector('[data-busca]'), async d => { filtro.q = d.q || ''; await contas(el); });
    el.querySelectorAll('[data-situacao]').forEach(b => b.addEventListener('click', async () => { filtro.situacao = b.dataset.situacao; await contas(el); }));
    el.querySelector('[data-nova]').addEventListener('click', () => novaConta(planosLista));
    el.querySelectorAll('[data-editar-conta]').forEach(b => b.addEventListener('click', async () => {
        try { planoDaConta(await get('/contas/' + b.dataset.editarConta), planosLista, () => contas(el)); } catch (e) { aviso(e.message, 'erro'); }
    }));
    ligarConfigurar(el);
}

function ligarConfigurar(el) {
    el.querySelectorAll('[data-configurar]').forEach(b => b.addEventListener('click', async () => {
        const aba = window.open('', '_blank'); // abre já (antes do await) para o navegador não bloquear
        try {
            const s = await post(`/contas/${b.dataset.configurar}/suporte`);
            if (aba) aba.location.href = s.url; else location.href = s.url;
        } catch (e) { aba?.close(); aviso(e.message, 'erro'); }
    }));
}

async function novaConta(planosLista) {
    const segmentos = await get('/segmentos');
    const { el: m, fechar } = modal(html`<h2>Nova conta de cliente</h2>
        <p class="suave pequeno">A conta nasce no modelo e no plano escolhidos. Depois use "Configurar" para deixar tudo pronto antes de entregar.</p>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="n-emp">Empresa do cliente</label><input id="n-emp" name="empresa" maxlength="160" required></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="n-seg">Tipo de negócio</label><select id="n-seg" name="segmento">${segmentos.map(s => html`<option value="${s.codigo}">${s.nome}</option>`)}</select></div>
                <div class="campo"><label for="n-plano">Plano</label><select id="n-plano" name="planoId">${planosLista.filter(p => p.ativo).map(p => html`<option value="${p.id}">${p.nome}${p.precoMensal != null ? ' · ' + reais(p.precoMensal) : ''}</option>`)}</select></div>
            </div>
            <div class="campo"><label for="n-teste">Começa como</label><select id="n-teste" name="testeDias">
                <option value="14" selected>Teste grátis de 14 dias</option><option value="7">Teste grátis de 7 dias</option>
                <option value="30">Teste grátis de 30 dias</option><option value="0">Cliente pagante (sem teste)</option></select>
                <div class="dica">No teste o cliente usa o plano inteiro. 3 dias antes do fim o administrador recebe um e-mail; na data a conta é suspensa até você converter ou estender.</div></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="n-nome">Nome do administrador</label><input id="n-nome" name="nome" maxlength="120" required></div>
                <div class="campo"><label for="n-email">E-mail do administrador</label><input id="n-email" name="email" type="email" maxlength="160" required></div>
            </div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Criar conta</button></div></form>`);
    aoEnviar(m.querySelector('form'), async d => {
        const c = await post('/contas', { ...d, planoId: Number(d.planoId), testeDias: Number(d.testeDias) });
        fechar();
        await desenhar();
        mostrarSenha('Conta de ' + d.empresa + ' criada', d.nome, c.email, c.senhaProvisoria, location.origin);
    });
}

// ---------- uma conta ----------

async function detalhe(el, id) {
    const [c, hist, planosLista] = await Promise.all([get('/contas/' + id), get(`/contas/${id}/historico`), get('/planos')]);
    raiz.querySelector('[data-titulo]').textContent = c.nome;
    document.title = c.nome + ' · Console Vantia';
    const s = c.saude;
    const paradaPeloTeste = !c.ativa && c.bloqueioMotivo === 'O período de teste grátis terminou';
    const testeAberto = c.testeAte || paradaPeloTeste;
    montar(el, html`
        <a class="voltar" href="#/contas">← Contas dos clientes</a>
        <div class="cabecalho"><div><div class="titulo-ficha"><h1>${c.nome}</h1>${situacao(c)} ${seloSaude(s)}</div>
            <p class="suave">${c.segmentoNome || ''}${c.documento ? ' · CNPJ ' + c.documento : ''} · cliente desde ${dia(c.criadoEm.slice(0, 10))}
                · administrador: ${c.admin || '—'} (${c.adminEmail || ''})</p></div>
            <div class="acoes-ficha">
                <button class="botao" type="button" data-configurar="${c.id}">Configurar</button>
                <button class="botao secundario" type="button" data-plano>Editar plano e valor</button>
                ${testeAberto ? html`<button class="botao secundario" type="button" data-converter>Virou cliente</button>
                    <button class="botao secundario" type="button" data-estender>${paradaPeloTeste ? 'Reabrir teste' : 'Estender teste'}</button>` : ''}
                <button class="botao secundario" type="button" data-suspender>${c.ativa ? 'Suspender' : 'Reativar'}</button>
            </div></div>
        ${s.motivos.length ? html`<div class="alerta-conta ${s.nivel === 'RISCO' ? 'risco' : ''}">
            <strong>${s.nivel === 'RISCO' ? 'Em risco' : 'Atenção'}:</strong> ${s.motivos.join(' · ')}</div>` : ''}
        <div class="indicadores">
            <div class="cartao indicador"><div class="rotulo-ind">Valor mensal</div><div class="valor">${reais(c.valorMensal)}</div>
                <div class="detalhe">${c.valorCombinado != null ? 'combinado (tabela ' + reais(c.valorTabela) + ')' : 'preço de tabela'}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Entraram na semana</div><div class="valor">${s.usuariosAtivos7} de ${c.usuarios}</div>
                <div class="detalhe">${s.usuariosAtivos30} no mês${c.limiteUsuarios ? ' · limite ' + c.limiteUsuarios : ''}</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Oportunidades em 30 dias</div><div class="valor">${s.oportunidades30}</div>
                <div class="detalhe">${c.oportunidades} no total</div></div>
            <div class="cartao indicador"><div class="rotulo-ind">Último acesso</div><div class="valor pequeno-valor">${c.ultimoAcesso ? dataHora(c.ultimoAcesso) : 'nunca'}</div>
                <div class="detalhe">${s.mensagens30} mensagem(ns) em 30 dias</div></div>
        </div>
        <div class="grade-2 secoes">
            <section class="cartao"><h2>Implantação</h2>
                ${progresso(s.passosFeitos, s.passosTotal)}
                <ul class="lista-passos">${s.passos.map(p => html`<li class="${p.feito ? 'feito' : ''}"><span aria-hidden="true">${p.feito ? '✓' : '○'}</span> ${p.nome}
                    <span class="sr">${p.feito ? '(feito)' : '(falta)'}</span></li>`)}</ul>
                ${s.passosFeitos < s.passosTotal ? html`<p class="pequeno suave">Use "Configurar" para ajudar o cliente nos passos que faltam.</p>` : ''}
            </section>
            <section class="cartao"><h2>Plano e integrações</h2>
                <dl class="dados">
                    <div><dt>Plano</dt><dd><strong>${c.plano || 'sem plano'}</strong>${c.extras.length ? ' + ' + c.extras.map(nomeModulo).join(', ') : ''}</dd></div>
                    <div><dt>Módulos liberados</dt><dd>${chips([...c.modulos])}</dd></div>
                    ${c.testeAte ? html`<div><dt>Teste grátis</dt><dd>até ${dia(c.testeAte)} (${diasAte(c.testeAte) < 0 ? 'acabou' : 'faltam ' + diasAte(c.testeAte) + ' dia(s)'})</dd></div>`
                        : c.pagoDesde ? html`<div><dt>Pagante desde</dt><dd>${dia(c.pagoDesde)}</dd></div>` : ''}
                    ${s.whatsappConectado != null ? html`<div><dt>WhatsApp</dt><dd>${s.whatsappConectado ? html`<span class="selo verde">Conectado</span>` : html`<span class="selo cinza">Não conectado</span>`}
                        ${s.whatsappFalhas7 ? html` <span class="selo vermelho">${s.whatsappFalhas7} falha(s) na semana</span>` : ''}</dd></div>` : ''}
                    ${c.modulos.includes('lojas') ? html`<div><dt>Lojas virtuais</dt><dd>${s.lojas} conectada(s)${s.lojasErros7 ? html` <span class="selo vermelho">${s.lojasErros7} erro(s) na semana</span>` : ''}</dd></div>` : ''}
                    ${c.observacao ? html`<div><dt>Anotação interna</dt><dd>📝 ${c.observacao}</dd></div>` : ''}
                </dl>
            </section>
        </div>
        <section class="cartao"><h2>Histórico da conta</h2>
            ${hist.length ? html`<ul class="historico">${hist.map(h => html`<li><strong>${h.acaoNome}</strong>${h.detalhe ? ': ' + h.detalhe : ''}
                <div class="meta">${dataHora(h.em)} · ${h.quem || ''}</div></li>`)}</ul>`
                : html`<div class="vazio"><strong>Nada registrado ainda</strong></div>`}
        </section>`);
    const recarregar = () => detalhe(el, id);
    ligarConfigurar(el);
    el.querySelector('[data-plano]').addEventListener('click', () => planoDaConta(c, planosLista, recarregar));
    el.querySelector('[data-suspender]').addEventListener('click', () => suspender(c, recarregar));
    el.querySelector('[data-estender]')?.addEventListener('click', () => estender(c, paradaPeloTeste, recarregar));
    el.querySelector('[data-converter]')?.addEventListener('click', () => converter(c, recarregar));
}

function planoDaConta(c, planosLista, depois) {
    const { el: m, fechar } = modal(html`<h2>Editar ${c.nome}</h2>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="p-plano">Plano</label><select id="p-plano" name="planoId">${planosLista.map(p => html`<option value="${p.id}" ${p.id === c.planoId ? 'selected' : ''}>${p.nome}${p.ativo ? '' : ' (inativo)'}</option>`)}</select></div>
                <div class="campo"><label for="p-max">Limite de usuários ativos</label><input id="p-max" name="maxUsuarios" inputmode="numeric" value="${c.maxUsuarios ?? ''}" placeholder="o do plano">
                    <div class="dica">Vazio = o limite do plano.</div></div>
            </div>
            <div class="pequeno suave" style="margin-bottom:6px">O plano já inclui: <span data-inclui></span></div>
            <div class="suave pequeno" style="margin-bottom:6px">Módulos extras (além do plano):</div>
            <div class="caixas" data-extras></div>
            <div class="campo" style="margin-top:12px"><label for="p-valor">Valor combinado por mês (R$)</label>
                <input id="p-valor" name="valorCombinado" inputmode="decimal" value="${valorCampo(c.valorCombinado)}" placeholder="preço de tabela">
                <div class="dica">Preço de tabela agora: <strong data-tabela></strong>. Preencha só se negociou outro valor (desconto, pacote).</div></div>
            <div class="campo"><label for="p-obs">Anotação interna (o cliente não vê)</label><textarea id="p-obs" name="observacao" rows="3" maxlength="1000">${c.observacao || ''}</textarea></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Salvar</button></div></form>`);
    const form = m.querySelector('form');
    const precoExtra = k => modulos.find(x => x.chave === k)?.precoMensal;
    const desenharExtras = () => {
        const p = planosLista.find(x => x.id === Number(form.planoId.value));
        const doPlano = p ? p.modulos : [];
        const marcados = new Set([...m.querySelectorAll('[data-extra]:checked')].map(x => x.value).concat(c.extras));
        montar(m.querySelector('[data-inclui]'), chips(doPlano));
        montar(m.querySelector('[data-extras]'), html`${modulos.filter(x => !doPlano.includes(x.chave)).map(x => html`
            <label class="tipo" title="${x.descricao}"><input type="checkbox" data-extra value="${x.chave}" ${marcados.has(x.chave) ? 'checked' : ''}><span>${x.nome}${x.precoMensal != null ? ' · ' + reais(x.precoMensal) : ''}</span></label>`)}`);
        tabela();
    };
    const tabela = () => {
        const p = planosLista.find(x => x.id === Number(form.planoId.value));
        let t = p?.precoMensal != null ? Number(p.precoMensal) : null;
        for (const x of m.querySelectorAll('[data-extra]:checked')) { const v = precoExtra(x.value); if (v != null) t = (t || 0) + Number(v); }
        m.querySelector('[data-tabela]').textContent = t == null ? 'sem preço definido' : reais(t);
    };
    form.planoId.addEventListener('change', () => { c.extras = []; desenharExtras(); });
    m.querySelector('[data-extras]').addEventListener('change', tabela);
    desenharExtras();
    aoEnviar(form, async d => {
        const valor = numero(d.valorCombinado);
        if (Number.isNaN(valor)) throw new Error('Valor combinado inválido. Ex.: 450 ou 450,00');
        await put('/contas/' + c.id, { planoId: Number(d.planoId), extras: [...m.querySelectorAll('[data-extra]:checked')].map(x => x.value),
            maxUsuarios: d.maxUsuarios ? Number(d.maxUsuarios) : null, observacao: d.observacao, valorCombinado: valor });
        fechar();
        aviso('Plano e valor salvos. Os módulos valem na hora para o cliente.');
        await depois();
    });
}

function estender(c, reabrir, depois) {
    const { el: m, fechar } = modal(html`<h2>${reabrir ? 'Reabrir' : 'Estender'} o teste de ${c.nome}</h2>
        <p class="suave">${reabrir ? 'A conta volta a funcionar na hora, com tudo o que já foi cadastrado.' : 'O teste passa a terminar na nova data.'}</p>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="t-dias">Teste grátis por mais</label><select id="t-dias" name="dias">
                <option value="7">7 dias</option><option value="14" selected>14 dias</option><option value="30">30 dias</option></select>
                <div class="dica">Conta a partir de hoje.</div></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">${reabrir ? 'Reabrir' : 'Estender'}</button></div></form>`);
    aoEnviar(m.querySelector('form'), async d => {
        await put(`/contas/${c.id}/teste`, { dias: Number(d.dias) });
        fechar();
        aviso(reabrir ? 'Teste reaberto.' : 'Teste estendido.');
        await depois();
    });
}

function converter(c, depois) {
    const { el: m, fechar } = modal(html`<h2>${c.nome} virou cliente</h2>
        <p class="suave">Sai do teste grátis e passa a contar na receita. Plano atual: <strong>${c.plano || 'sem plano'}</strong>
            (tabela ${reais(c.valorTabela)}/mês). Para mudar o plano, use "Editar plano e valor".</p>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="v-valor">Valor combinado por mês (R$)</label>
                <input id="v-valor" name="valorCombinado" inputmode="decimal" value="${valorCampo(c.valorCombinado)}" placeholder="preço de tabela">
                <div class="dica">Deixe vazio para usar o preço de tabela.</div></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Confirmar</button></div></form>`);
    aoEnviar(m.querySelector('form'), async d => {
        const valor = numero(d.valorCombinado);
        if (Number.isNaN(valor)) throw new Error('Valor inválido. Ex.: 450 ou 450,00');
        await post(`/contas/${c.id}/converter`, { valorCombinado: valor });
        fechar();
        aviso('Pronto: ' + c.nome + ' agora é cliente pagante.');
        await depois();
    });
}

async function suspender(c, depois) {
    if (!c.ativa) {
        if (!await confirmar('Reativar ' + c.nome + '?', 'A equipe do cliente volta a entrar normalmente.', 'Reativar')) return;
        await put(`/contas/${c.id}/suspensao`, { suspender: false });
        aviso('Conta reativada.');
        return depois();
    }
    const { el: m, fechar } = modal(html`<h2>Suspender ${c.nome}?</h2>
        <p>Ninguém da empresa consegue entrar e quem estiver usando sai na hora. Os dados ficam guardados.</p>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="campo"><label for="s-mot">Motivo (aparece para o cliente no login)</label><input id="s-mot" name="motivo" maxlength="200" required placeholder="Ex.: fatura de novembro em aberto"></div>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao perigo" type="submit">Suspender</button></div></form>`);
    aoEnviar(m.querySelector('form'), async d => {
        await put(`/contas/${c.id}/suspensao`, { suspender: true, motivo: d.motivo });
        fechar();
        aviso('Conta suspensa.');
        await depois();
    });
}

// ---------- planos e preços ----------

async function planos(el) {
    const [lista, mods] = await Promise.all([get('/planos'), get('/modulos')]);
    modulos = mods;
    montar(el, html`
        <div class="cabecalho"><div><h1>Planos e preços</h1>
            <p class="suave">Cada plano libera módulos, um limite de usuários e tem um preço mensal. Todo cliente tem a base: CRM, funil, pipeline,
                relacionamento, agenda, equipe, chat interno e relatórios. Mudar um plano vale na hora para todas as contas dele.</p></div>
            <button class="botao" type="button" data-novo>Novo plano</button></div>
        <div class="grade-planos">${lista.map(p => html`
            <section class="cartao plano-cartao ${p.ativo ? '' : 'inativo'}">
                <header><h2>${p.nome}</h2>${p.ativo ? '' : html`<span class="selo cinza">Inativo</span>`}</header>
                <div class="valor-grande">${p.precoMensal != null ? reais(p.precoMensal) : html`<span class="suave pequeno">sem preço</span>`}<span class="pequeno suave">${p.precoMensal != null ? '/mês' : ''}</span></div>
                <p class="suave pequeno">${p.descricao || ''}</p>
                <div class="plano-mods">${chips(p.modulos)}</div>
                <p class="pequeno">${p.maxUsuarios ? 'Até ' + p.maxUsuarios + ' usuários' : 'Usuários ilimitados'} · ${p.contas} conta(s)</p>
                <button class="botao secundario mini" type="button" data-editar="${p.id}">Editar</button>
            </section>`)}</div>
        <section class="cartao"><h2>Módulos e preço como extra</h2>
            <p class="suave pequeno">Preço mensal quando o módulo é vendido avulso, além do plano. Entra no valor de tabela das contas que têm o extra.</p>
            <form data-precos novalidate><div class="erro-form" role="alert"></div>
                <div class="tabela-rolagem"><table class="tabela-dados">
                    <thead><tr><th>Módulo</th><th>O que libera</th><th>Preço como extra (R$/mês)</th></tr></thead>
                    <tbody>${modulos.map(x => html`<tr><td><strong>${x.nome}</strong></td><td class="pequeno">${x.descricao}</td>
                        <td><input name="${x.chave}" inputmode="decimal" value="${valorCampo(x.precoMensal)}" placeholder="sem preço" aria-label="Preço de ${x.nome}" style="max-width:140px"></td></tr>`)}</tbody>
                </table></div>
                <button class="botao" type="submit">Salvar preços</button></form></section>`);
    el.querySelector('[data-novo]').addEventListener('click', () => formPlano(el, null));
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', () => formPlano(el, lista.find(p => p.id === Number(b.dataset.editar)))));
    aoEnviar(el.querySelector('[data-precos]'), async d => {
        const mudou = modulos.filter(x => {
            const v = numero(d[x.chave]);
            if (Number.isNaN(v)) throw new Error('Preço inválido em ' + x.nome + '. Ex.: 90 ou 89,90');
            return (v ?? null) !== (x.precoMensal == null ? null : Number(x.precoMensal));
        });
        for (const x of mudou) await put(`/modulos/${x.chave}/preco`, { precoMensal: numero(d[x.chave]) });
        aviso(mudou.length ? 'Preços salvos.' : 'Nada mudou.');
        await planos(el);
    });
}

function formPlano(el, p) {
    const { el: m, fechar } = modal(html`<h2>${p ? 'Editar ' + p.nome : 'Novo plano'}</h2>
        <form novalidate><div class="erro-form" role="alert"></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="pl-nome">Nome</label><input id="pl-nome" name="nome" maxlength="60" value="${p?.nome || ''}" required></div>
                <div class="campo"><label for="pl-preco">Preço por mês (R$)</label><input id="pl-preco" name="precoMensal" inputmode="decimal" value="${valorCampo(p?.precoMensal)}" placeholder="sem preço"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="pl-max">Limite de usuários</label><input id="pl-max" name="maxUsuarios" inputmode="numeric" value="${p?.maxUsuarios ?? ''}" placeholder="ilimitado"></div>
            </div>
            <div class="campo"><label for="pl-desc">Descrição</label><input id="pl-desc" name="descricao" maxlength="300" value="${p?.descricao || ''}"></div>
            <div class="suave pequeno" style="margin-bottom:6px">Módulos incluídos:</div>
            <div class="caixas">${modulos.map(x => html`<label class="tipo" title="${x.descricao}"><input type="checkbox" data-mod value="${x.chave}" ${p?.modulos.includes(x.chave) ? 'checked' : ''}><span>${x.nome}</span></label>`)}</div>
            <label class="linha-check" style="margin-top:12px"><input type="checkbox" name="ativo" value="true" ${!p || p.ativo ? 'checked' : ''}> Disponível para novas contas</label>
            <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Salvar</button></div></form>`);
    aoEnviar(m.querySelector('form'), async d => {
        const preco = numero(d.precoMensal);
        if (Number.isNaN(preco)) throw new Error('Preço inválido. Ex.: 299 ou 299,90');
        const corpo = { nome: d.nome, descricao: d.descricao, maxUsuarios: d.maxUsuarios ? Number(d.maxUsuarios) : null, precoMensal: preco,
            modulos: [...m.querySelectorAll('[data-mod]:checked')].map(x => x.value), ativo: d.ativo === 'true' };
        if (p) await put('/planos/' + p.id, corpo); else await post('/planos', corpo);
        fechar();
        aviso('Plano salvo.');
        await planos(el);
    });
}

// ---------- equipe Vantia e minha conta ----------

async function equipe(el) {
    const lista = await get('/operadores');
    montar(el, html`
        <div class="cabecalho"><div><h1>Equipe Vantia</h1><p class="suave">Quem entra no Console.</p></div>
            <button class="botao" type="button" data-novo>Nova pessoa</button></div>
        <div class="cartao"><div class="tabela-rolagem"><table class="tabela-dados">
            <thead><tr><th>Nome</th><th>E-mail</th><th>Situação</th><th>Último acesso</th><th></th></tr></thead>
            <tbody>${lista.map(o => html`<tr>
                <td><strong>${o.nome}</strong>${o.id === eu.id ? html` <span class="suave pequeno">(você)</span>` : ''}</td>
                <td>${o.email}</td>
                <td>${!o.ativo ? html`<span class="selo cinza">Desativado</span>` : html`<span class="selo verde">Ativo</span>`}${o.doisFatores ? html` <span class="selo">2 etapas</span>` : ''}</td>
                <td>${o.ultimoAcesso ? dataHora(o.ultimoAcesso) : html`<span class="suave">nunca</span>`}</td>
                <td><div class="acoes">${o.id !== eu.id ? html`
                    <button class="botao secundario mini" type="button" data-ativo="${o.id}" data-valor="${!o.ativo}">${o.ativo ? 'Desativar' : 'Reativar'}</button>
                    ${o.doisFatores ? html`<button class="botao secundario mini" type="button" data-zerar="${o.id}" title="Perdeu o celular">Refazer 2 etapas</button>` : ''}` : ''}</div></td>
            </tr>`)}</tbody></table></div></div>`);
    el.querySelector('[data-novo]').addEventListener('click', () => {
        const { el: m, fechar } = modal(html`<h2>Nova pessoa na equipe Vantia</h2>
            <form novalidate><div class="erro-form" role="alert"></div>
                <div class="campo"><label for="o-nome">Nome</label><input id="o-nome" name="nome" maxlength="120" required></div>
                <div class="campo"><label for="o-email">E-mail</label><input id="o-email" name="email" type="email" maxlength="160" required></div>
                <div class="botoes"><button class="botao secundario" type="button" data-fechar>Cancelar</button><button class="botao" type="submit">Criar</button></div></form>`);
        aoEnviar(m.querySelector('form'), async d => {
            const r = await post('/operadores', d);
            fechar();
            await equipe(el);
            mostrarSenha('Acesso ao Console criado', d.nome, r.operador.email, r.senhaProvisoria, location.origin + '/console');
        });
    });
    el.querySelectorAll('[data-ativo]').forEach(b => b.addEventListener('click', async () => {
        await put(`/operadores/${b.dataset.ativo}/ativo`, { ativo: b.dataset.valor === 'true' });
        await equipe(el);
    }));
    el.querySelectorAll('[data-zerar]').forEach(b => b.addEventListener('click', async () => {
        if (!await confirmar('Refazer a verificação?', 'No próximo login (com a verificação ligada) a pessoa lê um QR code novo no app autenticador.', 'Refazer')) return;
        await post(`/operadores/${b.dataset.zerar}/zerar-2fa`);
        aviso('Pronto: no próximo login ela configura de novo.');
    }));
}

async function conta(el) {
    eu = await get('/eu');
    montar(el, html`<p class="suave">${eu.email} · Equipe Vantia${eu.doisFatores ? ' · verificação em duas etapas ligada' : ''}</p>
        <div class="cartao" style="max-width:520px"><h2>Trocar senha</h2>
            ${eu.trocarSenha ? html`<p class="pequeno aviso-exige">Você está com uma senha provisória: crie a sua.</p>` : ''}
            <form novalidate><div class="erro-form" role="alert"></div>
                <div class="campo"><label for="c-atual">Senha atual</label><input id="c-atual" name="atual" type="password" autocomplete="current-password" required></div>
                <div class="campo"><label for="c-nova">Nova senha</label><input id="c-nova" name="nova" type="password" autocomplete="new-password" required>
                    <div class="dica">Pelo menos 8 caracteres, com letras e números.</div></div>
                <button class="botao" type="submit">Trocar senha</button></form></div>`);
    aoEnviar(el.querySelector('form'), async d => {
        await put('/eu/senha', d);
        el.querySelector('form').reset();
        aviso('Senha trocada.');
        eu = await get('/eu');
    });
}

if (token()) iniciar(); else entrar();
