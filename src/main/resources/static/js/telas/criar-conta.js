import { api } from '../api.js';
import { html, montar, aoEnviar } from '../ui.js';
import { moldura } from './publico.js';

export async function tela(el, ctx) {
    // Modelo de partida: o CRM já nasce com menu, campos e funil do tipo de negócio.
    const segmentos = await api.get('/api/publico/segmentos').catch(() => []);
    montar(el, moldura(html`
        <h1>Criar conta</h1>
        <p class="suave">Você será o administrador e depois convida a sua equipe.</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo">
                <label for="empresa">Nome da empresa</label>
                <input id="empresa" name="empresa" autocomplete="organization" maxlength="160" required>
            </div>
            ${segmentos.length ? html`
            <div class="campo">
                <label for="segmento">Tipo de negócio</label>
                <select id="segmento" name="segmento">${segmentos.map(s => html`<option value="${s.codigo}">${s.nome}</option>`)}</select>
                <div class="dica" data-seg-dica>${segmentos[0].descricao}</div>
            </div>` : ''}
            <div class="campo">
                <label for="nome">Seu nome</label>
                <input id="nome" name="nome" autocomplete="name" maxlength="120" required>
            </div>
            <div class="campo">
                <label for="email">Seu e-mail</label>
                <input id="email" name="email" type="email" autocomplete="email" maxlength="160" required>
            </div>
            <div class="campo">
                <label for="senha">Senha</label>
                <input id="senha" name="senha" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div>
            </div>
            <button class="botao largo" type="submit">Criar conta</button>
        </form>
        <p class="rodape">Já tem conta? <a href="#/entrar">Entrar</a></p>`));
    el.querySelector('#empresa').focus();
    el.querySelector('#segmento')?.addEventListener('change', e => {
        el.querySelector('[data-seg-dica]').textContent = (segmentos.find(s => s.codigo === e.target.value)?.descricao || '') + ' Dá para mudar depois.';
    });
    aoEnviar(el.querySelector('form'), async d => ctx.entrou(await api.post('/api/publico/cadastro', d)));
}
