// Conversas (como a Comunicação do Nexo): uma lista só com a equipe (1 a 1 e grupos) e o WhatsApp
// dos clientes, cada conversa com o selo de onde vem (Equipe, Grupo, WhatsApp; o discador entra aqui
// também). E-mail fica na aba separada.
// Rotas: #/conversas, #/conversas/pessoa/{id}, #/conversas/grupo/{id}, #/conversas/WHATSAPP/{numero},
//        #/conversas/email[/{e-mail}] (o antigo #/conversas/EMAIL/{e-mail} também abre a aba de e-mail).
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso, dataHora, NOME_PAPEL } from '../ui.js';
import { campoBusca, ligarBuscas, confirmar } from '../comum.js';

const STATUS = { ENVIADA: '✓', ENTREGUE: '✓✓', LIDA: '✓✓', FALHOU: '!', SIMULADA: '•', RECEBIDA: '' };
const NOME_STATUS = { ENVIADA: 'Enviada', ENTREGUE: 'Entregue', LIDA: 'Lida', FALHOU: 'Não enviada', SIMULADA: 'Registrada (não saiu)', RECEBIDA: 'Recebida' };
const ORIGEM = { pessoa: ['Equipe', 'equipe'], grupo: ['Grupo', 'grupo'], WHATSAPP: ['WhatsApp', 'zap'], EMAIL: ['E-mail', 'mail'] };
const fone = n => {
    const d = String(n || '');
    const m = d.match(/^55(\d{2})(\d{4,5})(\d{4})$/);
    return m ? `(${m[1]}) ${m[2]}-${m[3]}` : (d.includes('@') ? d : '+' + d);
};
const iniciais = nome => String(nome || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase();
const quando = iso => {
    if (!iso) return '';
    const d = new Date(iso), hoje = new Date();
    return d.toDateString() === hoje.toDateString() ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
        : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
};
const selo = tipo => html`<span class="origem ${ORIGEM[tipo][1]}">${ORIGEM[tipo][0]}</span>`;

const st = { filtro: 'tudo', busca: '' };
let relogio = null;

export async function tela(el, ctx) {
    clearInterval(relogio);
    let [tipo, id] = [ctx.params[0] || null, ctx.params[1] ? decodeURIComponent(ctx.params[1]) : null];
    if (tipo === 'EMAIL') tipo = 'email';
    const aba = tipo === 'email' ? 'email' : 'chat';
    const estado = await api.get('/api/mensagens/estado');

    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <div><h1>Conversas</h1>
                <p class="suave">${aba === 'chat' ? 'Equipe e WhatsApp dos clientes no mesmo lugar. O selo mostra de onde vem cada conversa.'
                    : 'E-mails enviados para clientes pelo Vantia. A resposta do cliente chega na caixa de e-mail de quem enviou.'}</p></div>
        </div>
        <div class="abas-pilula" role="tablist" style="margin-bottom:14px">
            <button role="tab" type="button" aria-selected="${aba === 'chat'}" data-aba="">Chat</button>
            <button role="tab" type="button" aria-selected="${aba === 'email'}" data-aba="email">E-mail</button>
        </div>
        <div class="conversas ${id || (tipo && tipo !== 'email') ? 'com-aberta' : ''}">
            <aside class="conversas-lista" aria-label="Conversas">
                ${aba === 'chat' ? html`
                    <div class="conversas-ferramentas">
                        <input type="search" data-busca placeholder="Buscar pessoa, grupo ou cliente…" value="${st.busca}" aria-label="Buscar conversa">
                        <div class="chips" role="group" aria-label="Mostrar">
                            ${[['tudo', 'Tudo'], ['equipe', 'Equipe'], ['zap', 'WhatsApp']].map(([k, n]) => html`
                                <button type="button" class="chip ${st.filtro === k ? 'ativo' : ''}" aria-pressed="${st.filtro === k}" data-filtro="${k}">${n}</button>`)}
                        </div>
                        <div class="conversas-botoes">
                            <button class="botao secundario mini" type="button" data-novo-grupo>+ Grupo</button>
                            ${estado.whatsapp ? html`<button class="botao secundario mini" type="button" data-novo-zap>+ WhatsApp</button>` : ''}
                        </div>
                        ${!estado.whatsapp ? html`<div class="conectar-zap pequeno">
                            <strong>WhatsApp não conectado.</strong> ${ctx.eu.usuario.papel === 'ADMIN'
                                ? html`<a href="#/configuracoes/canais">Conectar o WhatsApp da empresa</a> para as conversas dos clientes aparecerem aqui.`
                                : 'Peça ao administrador para conectar o WhatsApp da empresa.'}</div>` : ''}
                    </div>` : html`
                    <div class="conversas-ferramentas">
                        ${estado.email ? html`<button class="botao secundario mini" type="button" data-novo-email>+ E-mail</button>`
                            : html`<div class="conectar-zap pequeno"><strong>E-mail não ligado.</strong> ${ctx.eu.usuario.papel === 'ADMIN'
                                ? html`<a href="#/configuracoes/canais">Ligar o envio de e-mail</a>.` : 'Peça ao administrador para ligar o envio de e-mail.'}</div>`}
                    </div>`}
                <div class="conversas-itens" data-itens><div class="carregando pequeno">Carregando…</div></div>
            </aside>
            <section class="conversa-aberta" data-aberta>
                ${id || (tipo && tipo !== 'email') ? html`<div class="carregando">Carregando…</div>` : html`<div class="vazio">Escolha uma conversa.</div>`}
            </section>
        </div>`);

    el.querySelectorAll('[data-aba]').forEach(b => b.addEventListener('click', () => ctx.ir('conversas' + (b.dataset.aba ? '/' + b.dataset.aba : ''))));
    const caixaLista = el.querySelector('[data-itens]');
    const caixaAberta = el.querySelector('[data-aberta]');
    const atual = { tipo: aba === 'email' ? (id ? 'EMAIL' : null) : tipo, id };

    let ultimaLista = '';
    const desenharLista = async () => {
        const itens = aba === 'chat' ? await itensChat() : await itensEmail();
        const chave = JSON.stringify(itens.map(i => [i.tipo, i.id, i.quando, i.naoLidas, i.online]));
        if (chave === ultimaLista) return;
        ultimaLista = chave;
        const visiveis = itens.filter(i => (aba === 'email' || st.filtro === 'tudo'
            || (st.filtro === 'equipe' && (i.tipo === 'pessoa' || i.tipo === 'grupo')) || (st.filtro === 'zap' && i.tipo === 'WHATSAPP'))
            && (!st.busca || (i.nome + ' ' + (i.sub || '')).toLowerCase().includes(st.busca.toLowerCase())));
        montar(caixaLista, visiveis.length ? html`${visiveis.map(i => html`
            <a class="conversa-item ${i.tipo === atual.tipo && String(i.id) === String(atual.id) ? 'ativa' : ''}"
               href="#/conversas/${aba === 'email' ? 'email' : i.tipo}/${encodeURIComponent(i.id)}">
                <span class="av ${ORIGEM[i.tipo][1]}" aria-hidden="true">${i.tipo === 'grupo' ? '#' : i.tipo === 'EMAIL' ? '@' : iniciais(i.nome)}
                    ${i.online ? html`<span class="online" title="Online agora"></span>` : ''}</span>
                <span class="conversa-txt">
                    <span class="conversa-nome"><strong>${i.nome}</strong></span>
                    <span class="suave pequeno">${i.previa ?? html`<em>${i.sub || 'sem mensagens ainda'}</em>`}</span>
                    <span class="conversa-origem">${selo(i.tipo)}${i.sub && i.previa != null ? html` <span class="suave pequeno">${i.sub}</span>` : ''}</span>
                </span>
                <span class="conversa-meta"><span class="suave pequeno">${quando(i.quando)}</span>
                    ${i.naoLidas ? html`<span class="sino-num">${i.naoLidas}</span>` : ''}</span>
            </a>`)}` : html`<div class="vazio pequeno">${st.busca || st.filtro !== 'tudo' ? 'Nada com esse filtro.' : aba === 'email' ? 'Nenhum e-mail enviado ainda.' : 'Ninguém por aqui ainda.'}</div>`);
    };

    // Ferramentas da lista
    el.querySelector('[data-busca]')?.addEventListener('input', e => { st.busca = e.target.value; ultimaLista = ''; desenharLista(); });
    el.querySelectorAll('[data-filtro]').forEach(b => b.addEventListener('click', () => {
        st.filtro = b.dataset.filtro;
        el.querySelectorAll('[data-filtro]').forEach(x => { x.classList.toggle('ativo', x === b); x.setAttribute('aria-pressed', x === b); });
        ultimaLista = ''; desenharLista();
    }));
    el.querySelector('[data-novo-grupo]')?.addEventListener('click', () => formGrupo(ctx, null));
    el.querySelector('[data-novo-zap]')?.addEventListener('click', () => novaMensagem(ctx, 'WHATSAPP'));
    el.querySelector('[data-novo-email]')?.addEventListener('click', () => novaMensagem(ctx, 'EMAIL'));

    await desenharLista();
    let atualizarAberta = null;
    if (atual.tipo === 'pessoa' || atual.tipo === 'grupo') atualizarAberta = await abrirEquipe(caixaAberta, ctx, atual.tipo, atual.id, desenharLista);
    else if (atual.tipo === 'WHATSAPP' || atual.tipo === 'EMAIL') atualizarAberta = await abrirCanal(caixaAberta, ctx, atual.tipo, atual.id, desenharLista);

    // Atualiza sozinho (mensagens novas, quem está online) enquanto a tela estiver aberta.
    relogio = setInterval(async () => {
        if (!el.isConnected || !location.hash.startsWith('#/conversas')) return clearInterval(relogio);
        if (document.hidden) return;
        await desenharLista().catch(() => null);
        if (atualizarAberta) await atualizarAberta().catch(() => null);
    }, 5000);
}

/** Equipe (pessoas e grupos) + WhatsApp, numa lista só ordenada pela última mensagem. */
async function itensChat() {
    const [chat, zap] = await Promise.all([api.get('/api/chat'), api.get('/api/mensagens/conversas').catch(() => [])]);
    const itens = [
        ...chat.grupos.map(g => ({ tipo: 'grupo', id: g.id, nome: g.nome, sub: g.membros + ' pessoas',
            previa: g.ultima ? (g.ultima.minha ? 'Você: ' : (g.ultima.deNome || '').split(' ')[0] + ': ') + g.ultima.texto : null,
            quando: g.ultima?.quando, naoLidas: g.naoLidas })),
        ...chat.pessoas.map(p => ({ tipo: 'pessoa', id: p.pessoa.id, nome: p.pessoa.nome, sub: NOME_PAPEL[p.pessoa.papel],
            previa: p.ultima ? (p.ultima.minha ? (p.ultima.lida ? '✓✓ ' : '✓ ') + 'Você: ' : '') + p.ultima.texto : null,
            quando: p.ultima?.quando, naoLidas: p.naoLidas, online: p.pessoa.online })),
        ...zap.filter(c => c.canal === 'WHATSAPP').map(c => ({ tipo: 'WHATSAPP', id: c.numero, nome: c.nome || fone(c.numero),
            sub: c.nome ? fone(c.numero) : 'cliente', previa: (c.ultimaDirecao === 'ENVIADA' ? 'Você: ' : '') + c.ultimoTexto,
            quando: c.quando, naoLidas: c.naoLidas })),
    ];
    return itens.sort((a, b) => (b.quando ? 1 : 0) - (a.quando ? 1 : 0) || String(b.quando || '').localeCompare(String(a.quando || ''))
        || a.nome.localeCompare(b.nome, 'pt-BR'));
}

async function itensEmail() {
    const lista = await api.get('/api/mensagens/conversas').catch(() => []);
    return lista.filter(c => c.canal === 'EMAIL').map(c => ({ tipo: 'EMAIL', id: c.numero, nome: c.nome || c.numero,
        sub: c.nome ? c.numero : null, previa: (c.ultimaDirecao === 'ENVIADA' ? 'Você: ' : '') + c.ultimoTexto, quando: c.quando, naoLidas: c.naoLidas }));
}

// ---------- conversa da equipe ----------

async function abrirEquipe(caixa, ctx, tipo, id, aoMudarLista) {
    const url = `/api/chat/${tipo}/${id}`;
    let dados = await api.get(url);
    const grupo = tipo === 'grupo';
    const eu = ctx.eu.usuario.id;
    const bolhas = d => html`${d.mensagens.length ? d.mensagens.map(m => html`
        <div class="bolha ${m.deId === eu ? 'minha' : 'dele'} ${m.apagada ? 'apagada' : ''}">
            ${grupo && m.deId !== eu ? html`<div class="bolha-autor">${m.deNome}</div>` : ''}
            <div class="bolha-texto">${m.apagada ? html`<em>mensagem apagada</em>` : m.texto}</div>
            <div class="bolha-meta">${dataHora(m.criadoEm)}${!grupo && m.deId === eu && !m.apagada
                ? html` <span class="${m.lida ? 'status-lida' : ''}" title="${m.lida ? 'Lida' : 'Enviada'}">${m.lida ? '✓✓' : '✓'}</span>` : ''}
                ${m.deId === eu && !m.apagada ? html` <button class="link apagar-msg" type="button" data-apagar="${m.id}" title="Apagar para todos">apagar</button>` : ''}</div>
        </div>`) : html`<div class="vazio pequeno">Nenhuma mensagem ainda. Diga oi!</div>`}`;
    const topo = d => grupo ? html`
            <div><strong>${d.nome}</strong> ${selo('grupo')}
                <div class="suave pequeno">${d.membros.map(m => m.id === eu ? 'você' : m.nome.split(' ')[0]).join(', ')}</div></div>
            <button class="botao secundario mini" type="button" data-membros>${d.podeEditar ? 'Editar grupo' : 'Membros'}</button>`
        : html`
            <div><strong>${d.pessoa.nome}</strong> ${selo('pessoa')}
                <div class="suave pequeno">${NOME_PAPEL[d.pessoa.papel]} · ${d.pessoa.online ? html`<span class="texto-online">online</span>`
                    : d.pessoa.vistoEm ? 'visto ' + dataHora(d.pessoa.vistoEm) : 'offline'}</div></div>`;

    montar(caixa, html`
        <header class="conversa-topo"><a class="botao secundario mini voltar-conversas" href="#/conversas">‹ Conversas</a><div data-topo class="conversa-topo-info"></div></header>
        <div class="bolhas" data-bolhas></div>
        <form class="compositor" novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="compositor-linha">
                <textarea name="texto" rows="2" maxlength="4000" aria-label="Mensagem" placeholder="Escreva para ${grupo ? 'o grupo' : dados.pessoa.nome.split(' ')[0]}…"></textarea>
                <button class="botao" type="submit">Enviar</button>
            </div>
        </form>`);
    const caixaBolhas = caixa.querySelector('[data-bolhas]');
    const desenhar = (rolar) => {
        montar(caixa.querySelector('[data-topo]'), topo(dados));
        const noFim = caixaBolhas.scrollHeight - caixaBolhas.scrollTop - caixaBolhas.clientHeight < 60;
        montar(caixaBolhas, bolhas(dados));
        if (rolar || noFim) caixaBolhas.scrollTop = caixaBolhas.scrollHeight;
        caixa.querySelector('[data-membros]')?.addEventListener('click', () => formGrupo(ctx, dados));
    };
    desenhar(true);
    document.querySelector('.conversa-item.ativa .sino-num')?.remove();
    caixaBolhas.addEventListener('click', async e => {
        const b = e.target.closest('[data-apagar]');
        if (!b || !await confirmar('Apagar a mensagem?', 'Ela some para todos e fica "mensagem apagada".', 'Apagar', true)) return;
        await api.del('/api/chat/mensagens/' + b.dataset.apagar);
        dados = await api.get(url); desenhar(); aoMudarLista();
    });
    const form = caixa.querySelector('form');
    form.texto.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
    form.texto.focus();
    aoEnviar(form, async d => {
        await api.post(url, { texto: d.texto });
        form.reset();
        dados = await api.get(url);
        desenhar(true);
        aoMudarLista();
        form.texto.focus();
    });
    let assinatura = JSON.stringify(dados.mensagens.map(m => [m.id, m.lida, m.apagada]));
    return async () => {
        const novo = await api.get(url);
        const a = JSON.stringify(novo.mensagens.map(m => [m.id, m.lida, m.apagada])) + (novo.pessoa?.online ?? '');
        if (a === assinatura) return;
        assinatura = a;
        dados = novo;
        desenhar();
    };
}

function formGrupo(ctx, g) {
    const eu = ctx.eu.usuario.id;
    const podeEditar = !g || g.podeEditar;
    api.get('/api/chat').then(({ pessoas: lista }) => {
        const pessoas = lista.map(i => i.pessoa);
        const membros = new Set((g?.membros || []).map(m => m.id));
        const { el, fechar } = modal(html`
            <h2>${g ? g.nome : 'Novo grupo'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                ${podeEditar ? html`<div class="campo"><label for="gr-nome">Nome do grupo</label><input id="gr-nome" name="nome" maxlength="80" value="${g?.nome || ''}" placeholder="Ex.: Time Sul" required></div>` : ''}
                <div class="suave pequeno" style="margin-bottom:6px">${podeEditar ? 'Quem participa:' : 'Participantes:'}</div>
                <div class="caixas">${pessoas.filter(p => p.id !== eu).map(p => html`
                    <label class="tipo"><input type="checkbox" data-membro value="${p.id}" ${membros.has(p.id) ? 'checked' : ''} ${podeEditar ? '' : 'disabled'}><span>${p.nome}</span></label>`)}</div>
                <div class="botoes">
                    ${g ? html`<button class="botao perigo" type="button" data-sair style="margin-right:auto">Sair do grupo</button>` : ''}
                    <button class="botao secundario" type="button" data-fechar>${podeEditar ? 'Cancelar' : 'Fechar'}</button>
                    ${podeEditar ? html`<button class="botao" type="submit">${g ? 'Salvar' : 'Criar grupo'}</button>` : ''}
                </div>
            </form>`);
        el.querySelector('[data-sair]')?.addEventListener('click', async () => {
            if (!await confirmar('Sair de ' + g.nome + '?', 'Você deixa de ver as mensagens do grupo.', 'Sair', true)) return;
            await api.post(`/api/chat/grupos/${g.id}/sair`);
            fechar();
            ctx.ir('conversas');
        });
        if (podeEditar) aoEnviar(el.querySelector('form'), async d => {
            const ids = [...el.querySelectorAll('[data-membro]:checked')].map(x => Number(x.value));
            if (g) {
                await api.put('/api/chat/grupos/' + g.id, { nome: d.nome, membros: ids });
                fechar();
                aviso('Grupo salvo.');
                ctx.ir('conversas/grupo/' + g.id);
            } else {
                const r = await api.post('/api/chat/grupos', { nome: d.nome, membros: ids });
                fechar();
                ctx.ir('conversas/grupo/' + r.id);
            }
        });
    });
}

// ---------- WhatsApp e e-mail ----------

async function abrirCanal(caixa, ctx, canal, numero, aoMudarLista) {
    const t = await api.get(`/api/mensagens/conversa?canal=${canal}&numero=${encodeURIComponent(numero)}`);
    const zap = canal === 'WHATSAPP';
    montar(caixa, html`
        <header class="conversa-topo">
            <a class="botao secundario mini voltar-conversas" href="#/conversas${zap ? '' : '/email'}">‹ Conversas</a>
            <div class="conversa-topo-info">
                <strong>${t.nome || fone(t.numero)}</strong> ${selo(canal)}
                <div class="suave pequeno">${fone(t.numero)}${t.organizacao ? ' · ' + t.organizacao : ''}</div>
            </div>
            ${t.contato ? html`<a class="botao secundario mini" href="#/contato/${t.contato.id}">Ver contato</a>`
                : html`<button class="botao secundario mini" type="button" data-vincular>Vincular a contato</button>`}
        </header>
        <div class="bolhas" data-bolhas>
            ${t.mensagens.map(m => html`
                <div class="bolha ${m.direcao === 'ENVIADA' ? 'minha' : 'dele'} ${m.status === 'FALHOU' ? 'falhou' : ''}">
                    ${m.assunto ? html`<div class="bolha-assunto">${m.assunto}</div>` : ''}
                    <div class="bolha-texto">${m.texto}</div>
                    <div class="bolha-meta">${m.direcao === 'ENVIADA' && m.usuario ? m.usuario.nome + ' · ' : ''}${dataHora(m.criadoEm)}
                        ${m.direcao === 'ENVIADA' ? html`<span class="status-${m.status.toLowerCase()}" title="${NOME_STATUS[m.status]}"> ${STATUS[m.status]}</span>` : ''}</div>
                    ${m.erro ? html`<div class="bolha-erro">${m.erro}</div>` : ''}
                </div>`)}
        </div>
        <form class="compositor" novalidate>
            <div class="erro-form" role="alert"></div>
            ${zap && !t.podeTextoLivre ? html`
                <p class="pequeno aviso-exige">Já passaram 24 h desde a última mensagem do cliente (ou ele nunca escreveu). A Meta só deixa enviar
                    um <strong>modelo aprovado</strong>: informe o nome dele abaixo.</p>
                <div class="campo"><label for="cv-modelo">Modelo aprovado na Meta</label><input id="cv-modelo" name="modeloMeta" placeholder="ex.: retomar_contato"></div>` : ''}
            ${!zap ? html`<div class="campo"><label for="cv-assunto">Assunto</label><input id="cv-assunto" name="assunto" maxlength="200"
                value="${t.mensagens.filter(m => m.assunto).map(m => m.assunto.startsWith('Re:') ? m.assunto : 'Re: ' + m.assunto).pop() || ''}"></div>` : ''}
            <div class="compositor-linha">
                <textarea name="texto" rows="2" maxlength="4000" aria-label="Mensagem" placeholder="Escreva a mensagem"></textarea>
                <button class="botao" type="submit">Enviar</button>
            </div>
        </form>`);
    document.querySelector('.conversa-item.ativa .sino-num')?.remove();
    const bolhas = caixa.querySelector('[data-bolhas]');
    bolhas.scrollTop = bolhas.scrollHeight;
    const form = caixa.querySelector('form');
    form.texto.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
    aoEnviar(form, async d => {
        const m = await api.post('/api/mensagens', {
            canal, para: numero, contatoId: t.contato?.id || null, texto: d.texto, assunto: d.assunto, modeloMeta: d.modeloMeta || null,
        });
        if (m.status === 'FALHOU') aviso(m.erro || 'A mensagem não foi enviada.', 'erro');
        await abrirCanal(caixa, ctx, canal, numero, aoMudarLista);
        aoMudarLista();
        caixa.querySelector('textarea')?.focus();
    });
    caixa.querySelector('[data-vincular]')?.addEventListener('click', () => vincular(caixa, ctx, canal, numero, aoMudarLista));
    let assinatura = t.mensagens.map(m => m.id + m.status).join();
    return async () => {
        if (caixa.querySelector('textarea')?.value) return; // não atrapalha quem está digitando
        const novo = await api.get(`/api/mensagens/conversa?canal=${canal}&numero=${encodeURIComponent(numero)}`);
        const a = novo.mensagens.map(m => m.id + m.status).join();
        if (a !== assinatura) { assinatura = a; await abrirCanal(caixa, ctx, canal, numero, aoMudarLista); }
    };
}

function vincular(caixa, ctx, canal, numero, aoMudarLista) {
    const { el, fechar } = modal(html`
        <h2>Vincular ${fone(numero)} a um contato</h2>
        <p class="suave pequeno">As mensagens deste número passam a aparecer no contato e o próximo recebimento já chega com o nome dele.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            ${campoBusca({ nome: 'contatoId', tipo: 'contatos', rotulo: 'Contato' })}
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                <button class="botao" type="submit">Vincular</button>
            </div>
        </form>`);
    ligarBuscas(el);
    aoEnviar(el.querySelector('form'), async d => {
        if (!d.contatoId) throw new Error('Escolha o contato na lista.');
        await api.post('/api/mensagens/vincular', { canal, numero, contatoId: Number(d.contatoId) });
        fechar();
        aviso('Conversa vinculada.');
        await abrirCanal(caixa, ctx, canal, numero, aoMudarLista);
        aoMudarLista();
    });
}

function novaMensagem(ctx, canal) {
    const zap = canal === 'WHATSAPP';
    const { el, fechar } = modal(html`
        <h2>${zap ? 'Nova conversa no WhatsApp' : 'Novo e-mail'}</h2>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            ${campoBusca({ nome: 'contatoId', tipo: 'contatos', rotulo: 'Contato (opcional)', dica: 'Escolha um contato ou digite ' + (zap ? 'o número' : 'o e-mail') + ' abaixo.' })}
            <div class="campo"><label for="nm-para">${zap ? 'Telefone' : 'E-mail'}</label><input id="nm-para" name="para" placeholder="${zap ? '(11) 98888-7777' : 'nome@empresa.com'}"></div>
            ${zap ? html`<div class="campo"><label for="nm-modelo">Modelo aprovado na Meta (para iniciar conversa)</label><input id="nm-modelo" name="modeloMeta" placeholder="ex.: boas_vindas"></div>`
                : html`<div class="campo"><label for="nm-assunto">Assunto</label><input id="nm-assunto" name="assunto" maxlength="200"></div>`}
            <div class="campo"><label for="nm-texto">Mensagem</label><textarea id="nm-texto" name="texto" rows="5" maxlength="4000"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                <button class="botao" type="submit">Enviar</button>
            </div>
        </form>`);
    ligarBuscas(el);
    aoEnviar(el.querySelector('form'), async d => {
        const m = await api.post('/api/mensagens', {
            canal, contatoId: d.contatoId ? Number(d.contatoId) : null, para: d.para || null,
            assunto: d.assunto, texto: d.texto, modeloMeta: zap ? d.modeloMeta || null : null,
        });
        fechar();
        if (m.status === 'FALHOU') aviso(m.erro || 'A mensagem não foi enviada.', 'erro'); else aviso('Mensagem enviada.');
        ctx.ir('conversas/' + (zap ? 'WHATSAPP' : 'email') + '/' + encodeURIComponent(m.numero));
    });
}
