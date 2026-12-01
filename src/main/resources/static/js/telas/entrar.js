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
        <p class="rodape">Ainda não tem conta? <a href="#/criar-conta">Crie a da sua empresa</a></p>
        <p class="rodape pequeno">Esqueceu a senha? Peça ao administrador da sua empresa para redefinir.</p>`));
    el.querySelector('#email').focus();
    aoEnviar(el.querySelector('form'), async d => ctx.entrou(await api.post('/api/publico/entrar', d)));
}
