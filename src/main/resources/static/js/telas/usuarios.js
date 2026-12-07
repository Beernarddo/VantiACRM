import { api } from '../api.js';
import { esquecerEquipe } from '../comum.js';
import { html, montar, modal, aoEnviar, aviso, dataHora, NOME_PAPEL } from '../ui.js';

const opcoesPapel = atual => Object.entries(NOME_PAPEL).map(([v, n]) =>
    html`<option value="${v}" ${v === atual ? 'selected' : ''}>${n}</option>`);

const EXPLICA_PAPEL = html`
    <div class="dica">Administrador: tudo, inclusive usuários e empresa. Gestor: acompanha a equipe toda.
    Vendedor: trabalha a própria carteira.</div>`;

export async function tela(el, ctx) {
    const admin = ctx.eu.usuario.papel === 'ADMIN';
    const lista = await api.get('/api/usuarios');

    montar(el, html`
        <div class="cabecalho">
            <div>
                <h1>Equipe</h1>
                <p class="suave">${lista.filter(u => u.ativo).length} ativo(s) de ${lista.length}${ctx.eu.empresa.maxUsuarios
                    ? ` · seu plano permite até ${ctx.eu.empresa.maxUsuarios} ativos` : ''}</p>
            </div>
            ${admin ? html`<button class="botao" type="button" data-novo>Novo usuário</button>` : ''}
        </div>
        <div class="cartao" style="padding:8px 12px">
            <div class="tabela-rolagem">
                <table>
                    <thead><tr>
                        <th>Nome</th><th class="opcional">E-mail</th><th>Papel</th><th class="opcional">Time</th><th>Situação</th>
                        <th class="opcional">Último acesso</th>${admin ? html`<th><span class="suave" style="position:absolute;left:-9999px">Ações</span></th>` : ''}
                    </tr></thead>
                    <tbody>
                        ${lista.map(u => html`
                            <tr>
                                <td><strong>${u.nome}</strong>${u.id === ctx.eu.usuario.id ? html` <span class="suave pequeno">(você)</span>` : ''}</td>
                                <td class="opcional">${u.email}</td>
                                <td>${NOME_PAPEL[u.papel]}</td>
                                <td class="opcional">${u.gestorId ? (lista.find(g => g.id === u.gestorId)?.nome || '—') : html`<span class="suave">—</span>`}</td>
                                <td>${!u.ativo ? html`<span class="selo cinza">Desativado</span>`
                                    : u.trocarSenha ? html`<span class="selo ambar">Primeiro acesso pendente</span>`
                                    : html`<span class="selo verde">Ativo</span>`}${u.doisFatores ? html` <span class="selo" title="Verificação em duas etapas ligada">2 etapas</span>` : ''}</td>
                                <td class="opcional">${dataHora(u.ultimoAcesso)}</td>
                                ${admin ? html`<td><div class="acoes">
                                    <button class="botao secundario mini" type="button" data-editar="${u.id}">Editar</button>
                                    ${u.id !== ctx.eu.usuario.id ? html`<button class="botao secundario mini" type="button" data-senha="${u.id}">Nova senha</button>` : ''}
                                    ${u.doisFatores && u.id !== ctx.eu.usuario.id ? html`<button class="botao secundario mini" type="button" data-2fa="${u.id}" title="Para quem perdeu o celular">Desligar 2 etapas</button>` : ''}
                                </div></td>` : ''}
                            </tr>`)}
                    </tbody>
                </table>
            </div>
        </div>`);

    const recarregar = () => { esquecerEquipe(); return tela(el, ctx); };
    el.querySelector('[data-novo]')?.addEventListener('click', () => novo(recarregar));
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', () =>
        editar(lista.find(u => u.id === Number(b.dataset.editar)), ctx, recarregar, lista)));
    el.querySelectorAll('[data-senha]').forEach(b => b.addEventListener('click', () =>
        redefinir(lista.find(u => u.id === Number(b.dataset.senha)), recarregar)));
    el.querySelectorAll('[data-2fa]').forEach(b => b.addEventListener('click', async () => {
        const u = lista.find(x => x.id === Number(b.dataset['2fa']));
        const { confirmar } = await import('../comum.js');
        if (!await confirmar('Desligar a verificação de ' + u.nome + '?', 'Use quando a pessoa perdeu o celular e os códigos de recuperação. Ela entra só com a senha e pode ligar de novo em Meu perfil.', 'Desligar')) return;
        await api.del('/api/usuarios/' + u.id + '/2fa');
        aviso('Verificação desligada para ' + u.nome + '.');
        recarregar();
    }));
}

function novo(recarregar) {
    const { el, fechar } = modal(html`
        <h2>Novo usuário</h2>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo"><label for="n-nome">Nome</label><input id="n-nome" name="nome" maxlength="120" required></div>
            <div class="campo"><label for="n-email">E-mail</label><input id="n-email" name="email" type="email" maxlength="160" required></div>
            <div class="campo"><label for="n-papel">Papel</label><select id="n-papel" name="papel">${opcoesPapel('VENDEDOR')}</select>${EXPLICA_PAPEL}</div>
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                <button class="botao" type="submit">Criar usuário</button>
            </div>
        </form>`);
    aoEnviar(el.querySelector('form'), async d => {
        const r = await api.post('/api/usuarios', d);
        fechar();
        mostrarSenha(r.usuario, r.senhaProvisoria, 'Usuário criado');
        recarregar();
    });
}

function editar(u, ctx, recarregar, lista) {
    const souEu = u.id === ctx.eu.usuario.id;
    const { el, fechar } = modal(html`
        <h2>Editar usuário</h2>
        <p class="suave">${u.email}</p>
        <form novalidate>
            <div class="erro-form" role="alert"></div>
            <div class="campo"><label for="e-nome">Nome</label><input id="e-nome" name="nome" maxlength="120" value="${u.nome}" required></div>
            <div class="campo"><label for="e-papel">Papel</label><select id="e-papel" name="papel">${opcoesPapel(u.papel)}</select>${EXPLICA_PAPEL}</div>
            ${u.papel !== 'ADMIN' ? html`<div class="campo"><label for="e-gestor">Time (gestor)</label>
                <select id="e-gestor" name="gestorId"><option value="0">Sem time</option>
                    ${(lista || []).filter(g => g.papel === 'GESTOR' && g.ativo && g.id !== u.id).map(g => html`<option value="${g.id}" ${g.id === u.gestorId ? 'selected' : ''}>${g.nome}</option>`)}
                </select><div class="dica">O gestor passa a ver só as pessoas do time dele. Gestor sem ninguém no time vê todos.</div></div>` : ''}
            ${souEu ? '' : html`
                <div class="campo"><label for="e-ativo">Acesso</label>
                    <select id="e-ativo" name="ativo">
                        <option value="true" ${u.ativo ? 'selected' : ''}>Ativo</option>
                        <option value="false" ${u.ativo ? '' : 'selected'}>Desativado (não entra mais no sistema)</option>
                    </select>
                </div>`}
            <div class="botoes">
                <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                <button class="botao" type="submit">Salvar</button>
            </div>
        </form>`);
    aoEnviar(el.querySelector('form'), async d => {
        const corpo = { nome: d.nome, papel: d.papel };
        if (d.gestorId !== undefined) corpo.gestorId = Number(d.gestorId);
        if (d.ativo !== undefined) corpo.ativo = d.ativo === 'true';
        await api.put('/api/usuarios/' + u.id, corpo);
        fechar();
        aviso('Usuário atualizado.');
        if (souEu) await ctx.recarregarEu(); else recarregar();
    });
}

function redefinir(u, recarregar) {
    const { el, fechar } = modal(html`
        <h2>Gerar nova senha</h2>
        <p>${u.nome} vai receber uma senha provisória e terá de criar uma nova no próximo acesso. A senha atual deixa de funcionar.</p>
        <div class="erro-form" role="alert"></div>
        <div class="botoes">
            <button class="botao secundario" type="button" data-fechar>Cancelar</button>
            <button class="botao" type="button" data-confirmar>Gerar senha</button>
        </div>`);
    el.querySelector('[data-confirmar]').addEventListener('click', async ev => {
        ev.target.disabled = true;
        try {
            const r = await api.post(`/api/usuarios/${u.id}/redefinir-senha`);
            fechar();
            mostrarSenha(u, r.senhaProvisoria, 'Nova senha gerada');
            recarregar();
        } catch (e) {
            el.querySelector('.erro-form').textContent = e.message;
            ev.target.disabled = false;
        }
    });
}

export function mostrarSenha(u, senha, titulo) {
    const { el } = modal(html`
        <h2>${titulo}</h2>
        <p>Passe estes dados para <strong>${u.nome}</strong>. A senha aparece só agora.</p>
        <div class="pequeno suave">E-mail</div>
        <div style="margin-bottom:8px"><strong>${u.email}</strong></div>
        <div class="pequeno suave">Senha provisória</div>
        <div class="senha-mostrada">${senha}</div>
        <p class="pequeno suave">No primeiro acesso, o sistema pede para criar uma senha nova.</p>
        <div class="botoes">
            <button class="botao secundario" type="button" data-copiar>Copiar</button>
            <button class="botao" type="button" data-fechar>Pronto</button>
        </div>`);
    el.querySelector('[data-copiar]').addEventListener('click', async () => {
        const texto = `Acesso ao Vantia CRM\nEndereço: ${location.origin}\nE-mail: ${u.email}\nSenha provisória: ${senha}`;
        try { await navigator.clipboard.writeText(texto); aviso('Copiado.'); }
        catch { aviso('Não deu para copiar. Selecione a senha e copie.', 'erro'); }
    });
}
