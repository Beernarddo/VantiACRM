import { api } from '../api.js';
import { html, montar, aoEnviar, aviso, primeiroNome } from '../ui.js';
import { moldura } from './publico.js';

// Primeiro acesso com senha provisória (criada pelo administrador).
export async function tela(el, ctx) {
    montar(el, moldura(html`
        <h1>Olá, ${primeiroNome(ctx.eu.usuario.nome)}</h1>
        <p class="suave">Você entrou com uma senha provisória. Crie a sua para continuar.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo">
                <label for="atual">Senha provisória</label>
                <input id="atual" name="atual" type="password" autocomplete="current-password" required>
            </div>
            <div class="campo">
                <label for="nova">Nova senha</label>
                <input id="nova" name="nova" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div>
            </div>
            <div class="campo">
                <label for="confirma">Repita a nova senha</label>
                <input id="confirma" name="confirma" type="password" autocomplete="new-password" required>
            </div>
            <button class="botao largo" type="submit">Salvar e entrar</button>
        </form>
        <p class="rodape"><button class="link" type="button" data-sair>Sair</button></p>`));
    el.querySelector('#atual').focus();
    el.querySelector('[data-sair]').addEventListener('click', () => ctx.sair());
    aoEnviar(el.querySelector('form'), async d => {
        if (d.nova !== d.confirma) throw new Error('As duas senhas novas não são iguais.');
        await api.put('/api/eu/senha', { atual: d.atual, nova: d.nova });
        await ctx.recarregarEu(false);
        aviso('Senha criada. Tudo pronto.');
        ctx.ir('visao-geral');
    });
}
