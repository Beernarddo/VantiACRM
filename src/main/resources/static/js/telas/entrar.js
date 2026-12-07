import { api } from '../api.js';
import { html, montar, aoEnviar } from '../ui.js';
import { moldura } from './publico.js';

export async function tela(el, ctx) {
    montar(el, moldura(html`
        <h1>Entrar</h1>
        <p class="suave">Acesse a conta da sua empresa.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo">
                <label for="email">E-mail</label>
                <input id="email" name="email" type="email" autocomplete="username" required>
            </div>
            <div class="campo">
                <label for="senha">Senha</label>
                <input id="senha" name="senha" type="password" autocomplete="current-password" required>
            </div>
            <button class="botao largo" type="submit">Entrar</button>
        </form>
        <p class="rodape"><a href="#/esqueci">Esqueci minha senha</a></p>
        <p class="rodape">Ainda não tem conta? <a href="#/criar-conta">Crie a da sua empresa</a></p>`));
    el.querySelector('#email').focus();
    aoEnviar(el.querySelector('form'), async d => {
        const s = await api.post('/api/publico/entrar', d);
        if (s.desafio) return pedirCodigo(el, ctx, s.desafio);
        return ctx.entrou(s);
    });
}

/** Segundo passo: código do app autenticador (ou de recuperação). */
function pedirCodigo(el, ctx, desafio) {
    montar(el, moldura(html`
        <h1>Verificação em duas etapas</h1>
        <p class="suave">Abra o app autenticador no celular e digite o código de 6 números da Vantia.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo">
                <label for="codigo">Código</label>
                <input id="codigo" name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="9" required>
                <div class="dica">Perdeu o celular? Use um dos códigos de recuperação (ex.: AB12-CD34).</div>
            </div>
            <button class="botao largo" type="submit">Confirmar</button>
        </form>
        <p class="rodape"><a href="#/entrar" data-voltar>Voltar</a></p>`));
    el.querySelector('#codigo').focus();
    el.querySelector('[data-voltar]').addEventListener('click', e => { e.preventDefault(); tela(el, ctx); });
    aoEnviar(el.querySelector('form'), async d => {
        ctx.entrou(await api.post('/api/publico/entrar/2fa', { desafio, codigo: d.codigo }));
    });
}
