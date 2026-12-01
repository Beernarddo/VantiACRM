import { api } from '../api.js';
import { html, montar, primeiroNome } from '../ui.js';

export async function tela(el, ctx) {
    const { usuario, empresa } = ctx.eu;
    const gerencia = usuario.papel === 'ADMIN' || usuario.papel === 'GESTOR';
    const equipe = gerencia ? await api.get('/api/usuarios') : null;
    const ativos = equipe?.filter(u => u.ativo).length ?? 0;

    const passos = usuario.papel === 'ADMIN' ? [
        { feito: true, titulo: 'Conta criada', texto: 'Você é o administrador desta conta.' },
        { feito: !!empresa.documento, titulo: 'Dados da empresa', texto: 'Confira o nome e informe o CNPJ.', link: '#/empresa', acao: 'Abrir empresa' },
        { feito: ativos > 1, titulo: 'Convide sua equipe', texto: 'Cadastre gestores e vendedores. Cada um recebe uma senha provisória.', link: '#/usuarios', acao: 'Abrir usuários' },
        { feito: false, titulo: 'Contatos e funil de vendas', texto: 'Disponível na próxima atualização.' },
    ] : null;

    montar(el, html`
        <div class="cabecalho">
            <div>
                <h1>Olá, ${primeiroNome(usuario.nome)}</h1>
                <p class="suave">${empresa.nome}</p>
            </div>
        </div>
        ${gerencia ? html`
            <div class="grade-3" style="margin-bottom:24px">
                <div class="cartao indicador">
                    <div class="suave pequeno">Usuários ativos</div>
                    <div class="valor">${ativos}</div>
                </div>
            </div>` : ''}
        ${passos ? html`
            <div class="cartao">
                <h2>Primeiros passos</h2>
                <div style="display:grid;gap:16px;margin-top:16px">
                    ${passos.map((p, i) => html`
                        <div class="passo ${p.feito ? 'feito' : ''}">
                            <div class="num" aria-hidden="true">${p.feito ? '✓' : i + 1}</div>
                            <div>
                                <strong>${p.titulo}</strong>${p.feito ? html` <span class="selo verde">Feito</span>` : ''}
                                <div class="suave">${p.texto}</div>
                                ${!p.feito && p.link ? html`<a href="${p.link}" class="pequeno">${p.acao}</a>` : ''}
                            </div>
                        </div>`)}
                </div>
            </div>` : html`
            <div class="cartao">
                <h2>Tudo certo por aqui</h2>
                <p class="suave">Contatos, oportunidades e o funil de vendas chegam na próxima atualização.</p>
            </div>`}`);
}
