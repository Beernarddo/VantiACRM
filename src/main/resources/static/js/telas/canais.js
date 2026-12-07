// Configurações › WhatsApp e e-mail (admin): liga a API oficial do WhatsApp (Meta) e o envio de e-mail.
// Sem canal ligado, o "Enviar mensagem" continua abrindo o WhatsApp/e-mail do vendedor (wa.me/mailto).
import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';
import { confirmar } from '../comum.js';

export async function tela(el, ctx) {
    const c = await api.get('/api/canais');
    const w = c.WHATSAPP, e = c.EMAIL;
    const wd = w.dados || {}, ed = e.dados || {};
    const proprio = ed.modo === 'PROPRIO';

    montar(el, html`
        <div class="grade-2" style="align-items:start">
        <div class="cartao">
            <h2>WhatsApp ${w.configurado ? (w.ativo ? html`<span class="selo verde">Ligado</span>` : html`<span class="selo cinza">Desligado</span>`) : ''}</h2>
            <p class="suave pequeno">Usa a <strong>API oficial do WhatsApp</strong> (WhatsApp Business Platform, da Meta). As mensagens saem do número
                da empresa, as respostas dos clientes chegam em <strong>Conversas</strong> e ficam no histórico.</p>
            <details class="passos"><summary>Como conseguir os dados na Meta</summary>
                <ol class="pequeno">
                    <li>Em <strong>developers.facebook.com</strong>, crie um app do tipo "Empresa" e adicione o produto <strong>WhatsApp</strong>.</li>
                    <li>Em WhatsApp › Configuração da API, cadastre e verifique o número da empresa. Copie o <strong>Phone number ID</strong>.</li>
                    <li>No Gerenciador de Negócios, crie um <strong>usuário do sistema</strong> com permissão whatsapp_business_messaging e gere um
                        <strong>token permanente</strong>.</li>
                    <li>Em Configurações do app › Básico, copie a <strong>Chave secreta do app</strong> (App Secret).</li>
                    <li>Salve aqui. Depois, em WhatsApp › Configuração, cole a <strong>URL do webhook</strong> e o <strong>token de verificação</strong>
                        que aparecem abaixo e assine o campo <strong>messages</strong>.</li>
                </ol>
            </details>
            <form data-whats novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="cw-id">Phone number ID</label><input id="cw-id" name="phoneNumberId" inputmode="numeric" value="${wd.phoneNumberId || ''}" required></div>
                    <div class="campo"><label for="cw-num">Número (para mostrar)</label><input id="cw-num" name="numero" value="${wd.numero || ''}" placeholder="(11) 4000-0000"></div>
                </div>
                <div class="campo"><label for="cw-tok">Token de acesso permanente</label>
                    <input id="cw-tok" name="token" type="password" autocomplete="off" placeholder="${wd.tokenFinal ? 'guardado ' + wd.tokenFinal + ' (deixe vazio para manter)' : ''}"></div>
                <div class="campo"><label for="cw-sec">Chave secreta do app (App Secret)</label>
                    <input id="cw-sec" name="appSecret" type="password" autocomplete="off" placeholder="${wd.appSecretFinal ? 'guardada ' + wd.appSecretFinal + ' (deixe vazio para manter)' : ''}">
                    <div class="dica">Usada para conferir que o aviso veio mesmo da Meta.</div></div>
                <div class="botoes" style="justify-content:flex-start">
                    <button class="botao" type="submit">Salvar WhatsApp</button>
                    ${w.configurado ? html`<button class="botao secundario" type="button" data-testar="WHATSAPP">Testar conexão</button>` : ''}
                    ${w.configurado && w.ativo ? html`<button class="botao perigo" type="button" data-desligar="WHATSAPP">Desligar</button>` : ''}
                </div>
            </form>
            ${w.configurado ? html`
                <div class="webhook-caixa">
                    <div class="pequeno suave">URL do webhook (cole na Meta)</div>
                    <code data-copia>${w.webhookUrl}</code>
                    <div class="pequeno suave" style="margin-top:8px">Token de verificação</div>
                    <code data-copia>${w.verifyToken}</code>
                    <p class="pequeno suave" style="margin:8px 0 0">Clique para copiar. O endereço precisa ser público (https) para a Meta alcançar.</p>
                </div>` : ''}
        </div>

        <div class="cartao">
            <h2>E-mail ${e.configurado ? (e.ativo ? html`<span class="selo verde">Ligado</span>` : html`<span class="selo cinza">Desligado</span>`) : ''}</h2>
            <p class="suave pequeno">E-mails para clientes saem pelo Vantia e ficam na conversa. A resposta do cliente vai direto para a caixa do vendedor
                (o "responder para" é o e-mail dele).</p>
            <form data-email novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="tipos" role="radiogroup" aria-label="Servidor de e-mail" style="margin-bottom:12px">
                    <label class="tipo"><input type="radio" name="modo" value="VANTIA" ${proprio ? '' : 'checked'}><span>Servidor da Vantia</span></label>
                    <label class="tipo"><input type="radio" name="modo" value="PROPRIO" ${proprio ? 'checked' : ''}><span>Servidor da minha empresa (SMTP)</span></label>
                </div>
                ${!ed.vantiaConfigurado ? html`<p class="pequeno aviso-exige">O servidor da Vantia ainda não foi configurado neste ambiente: os e-mails ficam registrados, mas não saem.</p>` : ''}
                <div class="campo"><label for="ce-nome">Nome do remetente</label><input id="ce-nome" name="nomeRemetente" maxlength="80" value="${ed.nomeRemetente || ''}" placeholder="${ctx.eu.empresa.nome}"></div>
                <div data-smtp ${proprio ? '' : 'hidden'}>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="ce-host">Servidor SMTP</label><input id="ce-host" name="host" value="${ed.host || ''}" placeholder="smtp.gmail.com"></div>
                        <div class="campo"><label for="ce-porta">Porta</label><input id="ce-porta" name="porta" inputmode="numeric" value="${ed.porta || 587}"></div>
                    </div>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="ce-user">Usuário</label><input id="ce-user" name="usuario" autocomplete="off" value="${ed.usuario || ''}"></div>
                        <div class="campo"><label for="ce-senha">Senha</label><input id="ce-senha" name="senha" type="password" autocomplete="new-password"
                            placeholder="${ed.senhaFinal ? 'guardada (vazio = manter)' : ''}"></div>
                    </div>
                    <div class="campo"><label for="ce-rem">E-mail remetente</label><input id="ce-rem" name="remetente" type="email" value="${ed.remetente || ''}" placeholder="vendas@suaempresa.com.br"></div>
                </div>
                <div class="botoes" style="justify-content:flex-start">
                    <button class="botao" type="submit">Salvar e-mail</button>
                    ${e.configurado ? html`<button class="botao secundario" type="button" data-testar="EMAIL">Enviar teste para mim</button>` : ''}
                    ${e.configurado && e.ativo ? html`<button class="botao perigo" type="button" data-desligar="EMAIL">Desligar</button>` : ''}
                </div>
            </form>
        </div>
        </div>`);

    const fe = el.querySelector('[data-email]');
    fe.querySelectorAll('input[name=modo]').forEach(r => r.addEventListener('change', () => {
        fe.querySelector('[data-smtp]').hidden = fe.modo.value !== 'PROPRIO';
    }));
    aoEnviar(el.querySelector('[data-whats]'), async d => {
        await api.put('/api/canais/whatsapp', d);
        aviso('WhatsApp salvo.');
        await tela(el, ctx);
    });
    aoEnviar(fe, async d => {
        await api.put('/api/canais/email', { ...d, porta: d.porta ? Number(d.porta) : null, tls: true });
        aviso('E-mail salvo.');
        await tela(el, ctx);
    });
    el.querySelectorAll('[data-testar]').forEach(b => b.addEventListener('click', async () => {
        b.disabled = true;
        try { aviso((await api.post(`/api/canais/${b.dataset.testar}/testar`)).resultado); }
        catch (err) { aviso(err.message, 'erro'); }
        finally { b.disabled = false; }
    }));
    el.querySelectorAll('[data-desligar]').forEach(b => b.addEventListener('click', async () => {
        if (!await confirmar('Desligar?', 'As mensagens voltam a abrir no app do vendedor (wa.me / e-mail). A configuração fica guardada.', 'Desligar')) return;
        await api.del('/api/canais/' + b.dataset.desligar);
        await tela(el, ctx);
    }));
    el.querySelectorAll('[data-copia]').forEach(c => c.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(c.textContent); aviso('Copiado.'); } catch { }
    }));
}
