import { api } from '../api.js';
import { html, montar, aoEnviar, aviso, NOME_PAPEL } from '../ui.js';

export async function tela(el, ctx) {
    const u = ctx.eu.usuario;
    montar(el, html`
        <div class="cabecalho"><div><h1>Minha conta</h1><p class="suave">${u.email} · ${NOME_PAPEL[u.papel]}</p></div></div>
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
        </div>`);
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
