import { api } from '../api.js';
import { html, seguro, montar, aoEnviar, aviso, NOME_PAPEL, TEMAS, temaAtual, aplicarTema } from '../ui.js';
import { podeInstalar, instalar, jaInstalado, quandoMudar } from '../instalar.js';

/** App no celular: instalar (Chrome/Edge/Android) ou o passo a passo do iPhone. */
function desenharApp(caixa) {
    const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
    const desenhar = () => montar(caixa, html`
        <h2>App no celular ${jaInstalado() ? html`<span class="selo verde">Instalado</span>` : ''}</h2>
        <p class="suave pequeno">O Vantia funciona como app: ícone na tela inicial, abre em tela cheia e recebe os avisos.</p>
        ${jaInstalado() ? html`<p class="pequeno">Você já está usando o app instalado.</p>`
            : podeInstalar() ? html`<button class="botao" type="button" data-instalar>Instalar o Vantia</button>`
            : ios ? html`<p class="pequeno">No iPhone: abra no <strong>Safari</strong>, toque em <strong>Compartilhar</strong> e depois em <strong>Adicionar à Tela de Início</strong>.</p>`
            : html`<p class="pequeno">No celular, abra o Vantia no Chrome e use o menu <strong>⋮ › Instalar app</strong> (ou "Adicionar à tela inicial").</p>`}`);
    desenhar();
    const parar = quandoMudar(() => { if (!caixa.isConnected) return parar(); desenhar(); });
    caixa.addEventListener('click', async e => {
        if (!e.target.closest('[data-instalar]')) return;
        if (await instalar()) aviso('Vantia instalado. Procure o ícone na tela inicial.');
        desenhar();
    });
}

/** Chave VAPID (base64url) no formato que o pushManager.subscribe espera. */
const chaveBytes = b64 => {
    const s = atob((b64 + '='.repeat((4 - b64.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(s, c => c.charCodeAt(0));
};

/** Avisos neste aparelho (Web Push): tarefa chegando na hora e mensagem nova de cliente. */
async function desenharAvisos(caixa) {
    const suporta = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
    const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);
    const instalado = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
    let reg = null, insc = null, estado = { aparelhos: 0 };
    if (suporta) {
        reg = await navigator.serviceWorker.getRegistration('/').catch(() => null) || await navigator.serviceWorker.register('/sw.js').catch(() => null);
        insc = reg ? await reg.pushManager.getSubscription().catch(() => null) : null;
        estado = await api.get('/api/push').catch(() => estado);
    }
    const negado = suporta && Notification.permission === 'denied';
    montar(caixa, html`
        <h2>Avisos neste aparelho ${insc ? html`<span class="selo verde">Ligados</span>` : html`<span class="selo cinza">Desligados</span>`}</h2>
        <p class="suave pequeno">Avisa no celular ou no computador, mesmo com o Vantia fechado: tarefa chegando na hora e mensagem nova de cliente no WhatsApp.
            ${estado.aparelhos ? `Você tem ${estado.aparelhos} aparelho(s) com avisos ligados.` : ''}</p>
        ${!suporta ? html`<p class="pequeno aviso-exige">${ios && !instalado
            ? 'No iPhone, primeiro instale o Vantia: toque em Compartilhar › "Adicionar à Tela de Início", abra pelo ícone e volte aqui.'
            : 'Este navegador não aceita avisos. Use o Chrome, Edge, Firefox ou Safari atualizado.'}</p>`
            : negado ? html`<p class="pequeno aviso-exige">Os avisos foram bloqueados neste navegador. Libere em Configurações do site › Notificações e recarregue.</p>`
            : insc ? html`<div class="botoes" style="justify-content:flex-start">
                    <button class="botao secundario" type="button" data-teste>Mandar aviso de teste</button>
                    <button class="botao perigo" type="button" data-desligar-avisos>Desligar neste aparelho</button></div>`
            : html`<button class="botao" type="button" data-ligar-avisos>Ligar avisos neste aparelho</button>`}`);
    caixa.querySelector('[data-ligar-avisos]')?.addEventListener('click', async ev => {
        ev.target.disabled = true;
        try {
            if (await Notification.requestPermission() !== 'granted') throw new Error('Sem permissão para avisar. Clique em "Permitir" quando o navegador perguntar.');
            const s = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chaveBytes(estado.chave) });
            const j = s.toJSON();
            await api.post('/api/push/inscricoes', { endpoint: j.endpoint, keys: j.keys, aparelho: navigator.userAgent.slice(0, 160) });
            aviso('Avisos ligados neste aparelho.');
        } catch (e) {
            aviso(e.message || 'Não foi possível ligar os avisos.', 'erro');
        }
        desenharAvisos(caixa);
    });
    caixa.querySelector('[data-teste]')?.addEventListener('click', async () => {
        const r = await api.post('/api/push/teste');
        aviso(r.aparelhos ? 'Aviso enviado. Deve aparecer em alguns segundos.' : 'Nenhum aparelho ligado.');
    });
    caixa.querySelector('[data-desligar-avisos]')?.addEventListener('click', async () => {
        await api.post('/api/push/inscricoes/remover', { endpoint: insc.endpoint }).catch(() => null);
        await insc.unsubscribe().catch(() => null);
        aviso('Avisos desligados neste aparelho.');
        desenharAvisos(caixa);
    });
}

/** Verificação em duas etapas: ligar (QR code + código) e desligar (com a senha). */
function desenhar2fa(caixa, ctx) {
    const ligada = ctx.eu.usuario.doisFatores;
    montar(caixa, html`
        <h2>Verificação em duas etapas ${ligada ? html`<span class="selo verde">Ligada</span>` : html`<span class="selo cinza">Desligada</span>`}</h2>
        <p class="suave pequeno">${ligada
            ? 'Para entrar, além da senha, o sistema pede o código do app autenticador do seu celular.'
            : 'Protege a conta mesmo se alguém descobrir sua senha: para entrar, também é preciso o código que aparece no app autenticador do celular (Google Authenticator, Microsoft Authenticator, Authy…).'}</p>
        ${ligada ? html`
            <form data-desligar novalidate style="max-width:420px">
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="d2-senha">Sua senha, para desligar</label><input id="d2-senha" name="senha" type="password" autocomplete="current-password" required></div>
                <button class="botao perigo" type="submit">Desligar verificação</button>
            </form>` : html`<button class="botao" type="button" data-ligar>Ligar verificação em duas etapas</button>`}`);
    caixa.querySelector('[data-ligar]')?.addEventListener('click', async () => {
        const ini = await api.post('/api/eu/2fa');
        montar(caixa, html`
            <h2>Ligar verificação em duas etapas</h2>
            <div class="grade-2" style="align-items:start">
                <div>
                    <p><strong>1.</strong> No app autenticador do celular, toque em "+" e leia este QR code.</p>
                    <div class="qr-2fa">${seguro(ini.qrSvg)}</div>
                    <p class="pequeno suave">Sem câmera? Digite esta chave no app:<br><span class="segredo-2fa">${ini.segredo}</span></p>
                </div>
                <form novalidate>
                    <p><strong>2.</strong> Digite o código de 6 números que o app mostra.</p>
                    <div class="erro-form" role="alert"></div>
                    <div class="campo"><label for="a2-codigo">Código</label><input id="a2-codigo" name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required></div>
                    <div class="botoes" style="justify-content:flex-start">
                        <button class="botao" type="submit">Confirmar e ligar</button>
                        <button class="botao secundario" type="button" data-cancelar>Cancelar</button>
                    </div>
                </form>
            </div>`);
        caixa.querySelector('[data-cancelar]').addEventListener('click', () => desenhar2fa(caixa, ctx));
        caixa.querySelector('#a2-codigo').focus();
        aoEnviar(caixa.querySelector('form'), async d => {
            const r = await api.post('/api/eu/2fa/ativar', d);
            await ctx.recarregarEu(false);
            montar(caixa, html`
                <h2>Verificação ligada <span class="selo verde">Ligada</span></h2>
                <p><strong>Guarde estes códigos de recuperação</strong> num lugar seguro (fora do celular). Se perder o celular,
                    cada código vale para entrar uma vez. Eles aparecem só agora.</p>
                <div class="codigos-rec">${r.codigosRecuperacao.map(c => html`<span>${c}</span>`)}</div>
                <div class="botoes" style="justify-content:flex-start">
                    <button class="botao secundario" type="button" data-copiar>Copiar códigos</button>
                    <button class="botao" type="button" data-pronto>Pronto, guardei</button>
                </div>`);
            caixa.querySelector('[data-copiar]').addEventListener('click', async () => {
                try { await navigator.clipboard.writeText('Vantia CRM - códigos de recuperação\n' + r.codigosRecuperacao.join('\n')); aviso('Copiado.'); }
                catch { aviso('Não deu para copiar. Selecione os códigos e copie.', 'erro'); }
            });
            caixa.querySelector('[data-pronto]').addEventListener('click', () => desenhar2fa(caixa, ctx));
        });
    });
    const f = caixa.querySelector('[data-desligar]');
    if (f) aoEnviar(f, async d => {
        await api.post('/api/eu/2fa/desativar', d);
        await ctx.recarregarEu(false);
        aviso('Verificação em duas etapas desligada.');
        desenhar2fa(caixa, ctx);
    });
}

export async function tela(el, ctx) {
    const u = ctx.eu.usuario;
    montar(el, html`
        <p class="suave">${u.email} · ${NOME_PAPEL[u.papel]}</p>
        <div class="cartao">
            <h2>Aparência</h2>
            <p class="suave pequeno">Vale para este navegador.</p>
            <div class="tipos" role="radiogroup" aria-label="Tema">
                ${Object.entries(TEMAS).map(([k, nome]) => html`
                    <label class="tipo"><input type="radio" name="tema" value="${k}" ${k === temaAtual() ? 'checked' : ''}><span>${nome}</span></label>`)}
            </div>
        </div>
        <div class="grade-2">
            <div class="cartao">
                <h2>Seu nome</h2>
                <form data-nome novalidate>
                    <div class="erro-form" role="alert"></div>
                    <div class="campo"><label for="nome">Nome</label><input id="nome" name="nome" maxlength="120" value="${u.nome}" required></div>
                    <button class="botao" type="submit">Salvar</button>
                </form>
            </div>
            <div class="cartao">
                <h2>Trocar senha</h2>
                <form data-senha novalidate>
                    <div class="erro-form" role="alert"></div>
                    <div class="campo"><label for="atual">Senha atual</label><input id="atual" name="atual" type="password" autocomplete="current-password" required></div>
                    <div class="campo"><label for="nova">Nova senha</label><input id="nova" name="nova" type="password" autocomplete="new-password" required>
                        <div class="dica">Pelo menos 8 caracteres, com letras e números.</div></div>
                    <div class="campo"><label for="confirma">Repita a nova senha</label><input id="confirma" name="confirma" type="password" autocomplete="new-password" required></div>
                    <button class="botao" type="submit">Trocar senha</button>
                </form>
            </div>
        </div>
        <div class="cartao" data-2fa></div>
        <div class="cartao" data-avisos></div>
        <div class="cartao" data-app></div>`);
    desenharApp(el.querySelector('[data-app]'));
    desenhar2fa(el.querySelector('[data-2fa]'), ctx);
    desenharAvisos(el.querySelector('[data-avisos]'));
    el.querySelectorAll('input[name=tema]').forEach(r => r.addEventListener('change', () => {
        aplicarTema(r.value);
        aviso('Tema: ' + TEMAS[r.value] + '.');
    }));
    aoEnviar(el.querySelector('[data-nome]'), async d => {
        await api.put('/api/eu', d);
        aviso('Nome salvo.');
        await ctx.recarregarEu();
    });
    const formSenha = el.querySelector('[data-senha]');
    aoEnviar(formSenha, async d => {
        if (d.nova !== d.confirma) throw new Error('As duas senhas novas não são iguais.');
        await api.put('/api/eu/senha', { atual: d.atual, nova: d.nova });
        formSenha.reset();
        aviso('Senha trocada.');
    });
}
