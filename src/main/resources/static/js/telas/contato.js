import { api } from '../api.js';
import { html, montar, aviso, dataHora } from '../ui.js';
import {
    reais, seloStatus, formContato, formOportunidade, formAtividade, listaAtividades, ligarAtividades, confirmar, gerencia,
    camposDe, mostrarCampos, botoesContato,
} from '../comum.js';

export async function tela(el, ctx) {
    const id = Number(ctx.params[0]);
    const [d, defs] = await Promise.all([api.get('/api/contatos/' + id), camposDe('CONTATO')]);
    const c = d.contato;

    montar(el, html`
        <a class="voltar" href="#/relacionamento/contatos">← Contatos</a>
        <div class="cabecalho">
            <div>
                <h1>${c.nome}</h1>
                <p class="suave">${[c.cargo, c.organizacao?.nome].filter(Boolean).join(' · ') || 'Sem empresa'}</p>
            </div>
            <div class="acoes-ficha">
                <button class="botao" type="button" data-nova-op>Nova oportunidade</button>
                <button class="botao secundario" type="button" data-editar>Editar</button>
                ${gerencia(ctx) ? html`<button class="botao secundario" type="button" data-excluir>Excluir</button>` : ''}
            </div>
        </div>
        <div class="ficha">
            <div>
                <section class="cartao">
                    <h2>Atividades</h2>
                    <div class="registrar">
                        <button class="botao secundario mini" type="button" data-registrar="LIGACAO">+ Ligação</button>
                        <button class="botao secundario mini" type="button" data-registrar="WHATSAPP">+ WhatsApp</button>
                        <button class="botao secundario mini" type="button" data-registrar="TAREFA">+ Tarefa</button>
                        <button class="botao secundario mini" type="button" data-registrar="NOTA">+ Nota</button>
                    </div>
                    ${listaAtividades(d.atividades)}
                </section>
                <section class="cartao">
                    <h2>Oportunidades</h2>
                    ${tabelaOps(d.oportunidades)}
                </section>
            </div>
            <aside class="lado">
                <section class="cartao">
                    <h3>Dados</h3>
                    <dl class="dados">
                        <div><dt>Telefone</dt><dd>${c.telefone ? html`<a href="tel:${c.telefone.replace(/[^\d+]/g, '')}">${c.telefone}</a>` : '—'}</dd></div>
                        <div><dt>E-mail</dt><dd>${c.email ? html`<a href="mailto:${c.email}">${c.email}</a>` : '—'}</dd></div>
                        <div><dt>Empresa</dt><dd>${c.organizacao ? html`<a href="#/organizacao/${c.organizacao.id}">${c.organizacao.nome}</a>` : '—'}</dd></div>
                        <div><dt>Responsável</dt><dd>${c.responsavel?.nome || '—'}</dd></div>
                        ${mostrarCampos(defs, c.extras)}
                        ${c.observacoes ? html`<div><dt>Observações</dt><dd style="white-space:pre-wrap">${c.observacoes}</dd></div>` : ''}
                        <div><dt>Cadastrado em</dt><dd>${dataHora(c.criadoEm)}</dd></div>
                    </dl>
                </section>
            </aside>
        </div>`);

    const recarregar = () => tela(el, ctx);
    ligarAtividades(el, ctx, d.atividades, recarregar);
    el.querySelectorAll('[data-registrar]').forEach(b => b.addEventListener('click', async () => {
        if (await formAtividade(ctx, { tipoInicial: b.dataset.registrar, vinculo: { contatoId: id, rotulo: c.nome } })) recarregar();
    }));
    el.querySelector('[data-editar]').addEventListener('click', async () => { if (await formContato(ctx, c)) recarregar(); });
    el.querySelector('[data-nova-op]').addEventListener('click', async () => {
        const op = await formOportunidade(ctx, { inicial: { contato: { id: c.id, nome: c.nome }, organizacao: c.organizacao } });
        if (op) ctx.ir('oportunidade/' + op.id);
    });
    el.querySelector('[data-excluir]')?.addEventListener('click', async () => {
        if (!await confirmar('Excluir contato', `Excluir "${c.nome}"? Só é possível se não houver oportunidades nem atividades ligadas.`, 'Excluir', true)) return;
        try { await api.del('/api/contatos/' + id); aviso('Contato excluído.'); ctx.ir('relacionamento/contatos'); }
        catch (e) { aviso(e.message, 'erro'); }
    });
}

export function tabelaOps(ops) {
    if (!ops.length) return html`<p class="suave">Nenhuma oportunidade.</p>`;
    return html`<div class="tabela-rolagem"><table>
        <thead><tr><th>Oportunidade</th><th>Situação</th><th class="num">Valor</th><th class="opcional">Responsável</th></tr></thead>
        <tbody>${ops.map(o => html`
            <tr>
                <td><a class="forte" href="#/oportunidade/${o.id}">${o.titulo}</a></td>
                <td>${o.status === 'ABERTA' ? o.etapa.nome : seloStatus(o.status)}</td>
                <td class="num">${reais(o.valor)}</td>
                <td class="opcional">${o.responsavel.nome}</td>
            </tr>`)}</tbody>
    </table></div>`;
}
