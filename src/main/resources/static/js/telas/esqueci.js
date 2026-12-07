// "Esqueci minha senha": manda um link por e-mail (vale 1 hora) e, pelo link, cria a senha nova.
import { api } from '../api.js';
import { html, montar, aoEnviar } from '../ui.js';
import { moldura } from './publico.js';

export async function tela(el, ctx) {
    montar(el, moldura(html`
        <h1>Esqueci minha senha</h1>
        <p class="suave">Digite o e-mail da sua conta. Mandamos um link para você criar uma senha nova.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo"><label for="email">E-mail</label>
                <input id="email" name="email" type="email" autocomplete="username" required></div>
            <button class="botao largo" type="submit">Enviar link</button>
        </form>
        <p class="rodape"><a href="#/entrar">Voltar para entrar</a></p>`));
    el.querySelector('#email').focus();
    aoEnviar(el.querySelector('form'), async d => {
        await api.post('/api/publico/esqueci', d);
        montar(el, moldura(html`
            <h1>Confira seu e-mail</h1>
            <p>Se <strong>${d.email}</strong> tem conta no Vantia, o link para criar a nova senha chega em alguns minutos.
                Ele vale por 1 hora. Olhe também a caixa de spam.</p>
            <p class="rodape"><a href="#/entrar">Voltar para entrar</a></p>`));
    });
}

/** Rota #/redefinir/{token} (link do e-mail). */
export async function redefinir(el, ctx) {
    const token = ctx.params[0] || '';
    montar(el, moldura(html`
        <h1>Criar nova senha</h1>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo"><label for="senha">Nova senha</label>
                <input id="senha" name="senha" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div></div>
            <div class="campo"><label for="confirma">Repita a nova senha</label>
                <input id="confirma" name="confirma" type="password" autocomplete="new-password" required></div>
            <button class="botao largo" type="submit">Salvar senha</button>
        </form>
        <p class="rodape"><a href="#/esqueci">Pedir outro link</a></p>`));
    el.querySelector('#senha').focus();
    aoEnviar(el.querySelector('form'), async d => {
        if (d.senha !== d.confirma) throw new Error('As duas senhas não são iguais.');
        await api.post('/api/publico/redefinir', { token, senha: d.senha });
        montar(el, moldura(html`
            <h1>Senha criada</h1>
            <p>Pronto. Agora entre com o seu e-mail e a senha nova.</p>
            <a class="botao largo" href="#/entrar">Entrar</a>`));
    });
}
