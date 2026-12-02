// Ficha do cliente (como a ficha do Pós Venda do Nexo): pós-venda, contatos do cliente,
// registrar contato + histórico de relacionamento, quem mudou o quê, oportunidades e atividades.
import { api } from '../api.js';
import { html, montar, aviso, dataHora, modal, aoEnviar } from '../ui.js';
import {
    reais, data, cnpjFmt, seloSituacao, seloFarol, botoesContato, formOrganizacao, formContato, formOportunidade,
    formAtividade, formPosVenda, formRelacionamento, listaAtividades, ligarAtividades, confirmar, gerencia, SITUACAO,
    camposDe, mostrarCampos, campoBusca, ligarBuscas,
} from '../comum.js';
import { tabelaOps } from './contato.js';

const linkSite = s => (/^https?:\/\//i.test(s) ? s : 'https://' + s);
const ROTULO = {
    farol: 'Farol', periodicidade: 'Periodicidade', statusPosVenda: 'Status do pós-venda', potencial: 'Potencial',
    share: 'Share', quantidadePa: 'Qtd. de PA', comentario: 'Comentário', situacao: 'Situação', responsavel: 'Responsável',
};
const valorCampo = (campo, v) => {
    if (v == null || v === '') return html`<i class="suave">vazio</i>`;
    if (campo === 'potencial') return reais(v);
    if (campo === 'share') return v + '%';
    if (campo === 'situacao') return SITUACAO[v] || v;
    return v.length > 80 ? v.slice(0, 80) + '…' : v;
};

export async function tela(el, ctx) {
    const id = Number(ctx.params[0]);
    const [d, defs] = await Promise.all([api.get('/api/organizacoes/' + id), camposDe('CLIENTE')]);
    const o = d.organizacao;

    montar(el, html`
        <a class="voltar" href="#/relacionamento/carteira">← Carteira</a>
        <div class="cabecalho" style="margin-bottom:12px">
            <div>
                <h1>${o.nome}</h1>
                <p class="suave" style="margin:2px 0 8px">${[o.nomeFantasia, cnpjFmt(o.documento)].filter(Boolean).join(' · ') || ' '}</p>
                <div class="acoes-ficha">${seloSituacao(o.situacao)} ${seloFarol(o.farol)}</div>
            </div>
            <div class="acoes-ficha">
                <button class="botao" type="button" data-registrar>Registrar contato</button>
                <button class="botao secundario" type="button" data-nova-op>Nova oportunidade</button>
                <button class="botao secundario" type="button" data-editar>Editar cadastro</button>
                ${gerencia(ctx) ? html`<button class="botao secundario" type="button" data-mesclar title="Juntar um cadastro duplicado neste">Mesclar duplicado</button>
                    <button class="botao secundario" type="button" data-excluir>Excluir</button>` : ''}
            </div>
        </div>
        ${o.farol === 'Roxo' ? html`<div class="alerta-roxo"><strong>Não contatar.</strong> Cliente com farol ROXO: não ligue nem mande mensagem sem alinhar antes com o responsável.</div>` : ''}

        <div class="grade-info cartao">
            <div><span>Responsável</span><strong>${o.responsavel?.nome || '—'}</strong></div>
            <div><span>Cliente desde</span><strong>${o.clienteDesde ? data(o.clienteDesde) : '—'}</strong></div>
            <div><span>Periodicidade de contato</span><strong>${o.periodicidade || '—'}</strong></div>
            <div><span>Último contato</span><strong class="${o.foraDaPeriodicidade ? 'atrasada' : ''}">${o.ultimoContato ? data(o.ultimoContato) : 'nunca'}${o.foraDaPeriodicidade ? ' · fora da periodicidade' : ''}</strong></div>
        </div>

        <div class="ficha">
            <div>
                <section class="cartao">
                    <div class="cabecalho" style="margin-bottom:12px"><h2 style="margin:0">Pós-venda</h2>
                        ${d.podeEditarPosVenda ? html`<button class="botao secundario mini" type="button" data-pos-venda>Editar</button>` : ''}</div>
                    <div class="grade-pv">
                        <div><span>Farol</span>${seloFarol(o.farol)}</div>
                        <div><span>Periodicidade</span><strong>${o.periodicidade || '—'}</strong></div>
                        <div><span>Status do pós-venda</span><strong>${o.statusPosVenda || '—'}</strong></div>
                        <div><span>Potencial</span><strong>${o.potencial != null ? reais(o.potencial) : '—'}</strong></div>
                        <div><span>Share</span><strong>${o.share != null ? o.share + '%' : '—'}</strong></div>
                        <div><span>Qtd. de PA</span><strong>${o.quantidadePa ?? '—'}</strong></div>
                    </div>
                    <div class="pv-comentario"><span>Comentário</span><div>${o.comentarioPosVenda || html`<i class="suave">sem comentário</i>`}</div></div>
                    ${d.alteracoes.length ? html`
                        <details class="alteracoes">
                            <summary>Quem mudou o quê (${d.alteracoes.length})</summary>
                            ${d.alteracoes.map(a => html`
                                <div class="alteracao">
                                    <div class="suave pequeno">${dataHora(a.data)} · <strong>${a.autor.nome}</strong></div>
                                    <div><span class="suave">${ROTULO[a.campo] || a.campo}:</span> ${a.campo === 'comentario'
                                        ? (a.depois ? html`alterado para “${valorCampo(a.campo, a.depois)}”` : 'apagado')
                                        : html`${a.antes ? html`${valorCampo(a.campo, a.antes)} → ` : ''}<strong>${valorCampo(a.campo, a.depois)}</strong>`}</div>
                                </div>`)}
                        </details>` : ''}
                </section>

                <section class="cartao">
                    <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Contatos do cliente</h2>
                        <button class="botao secundario mini" type="button" data-novo-contato>+ Contato</button></div>
                    ${d.contatos.length ? html`<ul class="atividades">${d.contatos.map(c => html`
                        <li class="atividade" data-contato="${c.id}"><div class="corpo">
                            <div><a class="forte" href="#/contato/${c.id}" style="font-weight:600">${c.nome}</a>
                                ${c.papeis.map(p => html` <span class="selo ${p === 'Legal' ? 'azul' : ''}">${p}</span>`)}</div>
                            ${c.cargo || c.departamento ? html`<div class="suave pequeno">${[c.cargo, c.departamento].filter(Boolean).join(' · ')}</div>` : ''}
                            <div class="acoes-contato">${botoesContato(c)}${!c.celular && !c.telefone && !c.email ? html`<span class="suave pequeno">sem telefone nem e-mail</span>` : ''}</div>
                        </div>
                        <button class="botao secundario mini" type="button" data-editar-contato="${c.id}">Editar</button></li>`)}</ul>`
                        : html`<p class="suave">Nenhuma pessoa de contato. Cadastre quem decide, quem paga e quem usa.</p>`}
                </section>

                <section class="cartao">
                    <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Relacionamento</h2>
                        <button class="botao mini" type="button" data-registrar>+ Registrar contato</button></div>
                    ${d.relacionamentos.length ? html`<ul class="historico-rel">${d.relacionamentos.map(r => html`
                        <li>
                            <div class="topo-rel"><strong>${data(r.data)}</strong> · ${r.tipo}${r.contato ? html` · com ${r.contato.nome}` : ''}
                                <span class="suave"> · ${r.autor.nome}${r.editadoEm ? ' (corrigido)' : ''}</span>
                                ${r.meu || gerencia(ctx) ? html`<span class="acoes-rel">
                                    <button class="link" type="button" data-corrigir="${r.id}">corrigir</button>
                                    <button class="link" type="button" data-apagar="${r.id}">apagar</button></span>` : ''}</div>
                            ${r.motivo ? html`<div class="motivo-rel">${r.motivo}</div>` : ''}
                            <div class="descricao-rel">${r.descricao}</div>
                        </li>`)}</ul>`
                        : html`<p class="suave">Nenhum contato registrado ainda.</p>`}
                </section>
            </div>
            <aside class="lado">
                <section class="cartao">
                    <h3>Dados cadastrais</h3>
                    <dl class="dados">
                        <div><dt>CNPJ</dt><dd>${cnpjFmt(o.documento) || '—'}</dd></div>
                        <div><dt>Nome fantasia</dt><dd>${o.nomeFantasia || '—'}</dd></div>
                        <div><dt>Segmento</dt><dd>${o.segmento || '—'}</dd></div>
                        ${mostrarCampos(defs, o.extras)}
                        <div><dt>Telefone</dt><dd>${o.telefone ? html`<a href="tel:${o.telefone.replace(/[^\d+]/g, '')}">${o.telefone}</a>` : '—'}</dd></div>
                        <div><dt>E-mail</dt><dd>${o.email ? html`<a href="mailto:${o.email}">${o.email}</a>` : '—'}</dd></div>
                        <div><dt>Site</dt><dd>${o.site ? html`<a href="${linkSite(o.site)}" target="_blank" rel="noopener noreferrer">${o.site}</a>` : '—'}</dd></div>
                        <div><dt>Endereço</dt><dd>${[o.endereco, [o.cidade, o.uf].filter(Boolean).join(' - ')].filter(Boolean).join(', ') || '—'}</dd></div>
                        ${o.observacoes ? html`<div><dt>Observações</dt><dd style="white-space:pre-wrap">${o.observacoes}</dd></div>` : ''}
                        <div><dt>Cadastrado em</dt><dd>${dataHora(o.criadoEm)}</dd></div>
                    </dl>
                </section>
                <section class="cartao grupo-empresas">
                    <div class="cabecalho" style="margin-bottom:8px"><h3 style="margin:0">Matriz e filiais</h3>
                        <button class="botao secundario mini" type="button" data-matriz>${d.matriz ? 'Trocar matriz' : 'Definir matriz'}</button></div>
                    ${d.matriz ? html`<p style="margin:0 0 8px">Filial de <a href="#/organizacao/${d.matriz.id}"><strong>${d.matriz.nome}</strong></a></p>` : ''}
                    ${d.filiais.length ? html`
                        <p class="suave pequeno" style="margin:0 0 6px">${d.filiais.length} filial(is):</p>
                        <ul class="filiais">${d.filiais.map(f => html`<li><a href="#/organizacao/${f.id}">${f.nome}</a>
                            <span class="suave pequeno">${[f.cidade, f.uf].filter(Boolean).join(' - ')}</span> ${seloSituacao(f.situacao)}</li>`)}</ul>
                        ${d.grupo ? html`<dl class="dados" style="margin-top:10px">
                            <div><dt>Grupo (${d.grupo.empresas} empresas) · em aberto</dt><dd>${d.grupo.abertas} · ${reais(d.grupo.valorAberto)}</dd></div>
                            <div><dt>Grupo · ganho</dt><dd>${d.grupo.ganhas} · ${reais(d.grupo.valorGanho)}</dd></div></dl>` : ''}`
                        : d.matriz ? '' : html`<p class="suave pequeno" style="margin:0">Sem matriz nem filiais. Se esta empresa for filial de outra, defina a matriz.</p>`}
                </section>
                <section class="cartao" data-anexos></section>
                <section class="cartao">
                    <h3>Oportunidades</h3>
                    ${tabelaOps(d.oportunidades)}
                </section>
                <section class="cartao">
                    <h3>Atividades</h3>
                    <div class="registrar">
                        <button class="botao secundario mini" type="button" data-atividade="TAREFA">+ Tarefa</button>
                        <button class="botao secundario mini" type="button" data-atividade="REUNIAO">+ Reunião</button>
                    </div>
                    ${listaAtividades(d.atividades)}
                </section>
            </aside>
        </div>`);

    const recarregar = () => tela(el, ctx);
    const ref = { id: o.id, nome: o.nome };
    const registrar = async (opcoes = {}) => { if (await formRelacionamento(o, d.contatos, opcoes)) recarregar(); };

    el.querySelectorAll('[data-registrar]').forEach(b => b.addEventListener('click', () => registrar()));
    el.querySelector('[data-pos-venda]')?.addEventListener('click', async () => { if (await formPosVenda(o)) recarregar(); });
    el.querySelector('[data-editar]').addEventListener('click', async () => { if (await formOrganizacao(ctx, o)) recarregar(); });
    el.querySelector('[data-novo-contato]').addEventListener('click', async () => { if (await formContato(ctx, null, { organizacao: ref })) recarregar(); });
    el.querySelectorAll('[data-editar-contato]').forEach(b => b.addEventListener('click', async () => {
        const c = d.contatos.find(x => String(x.id) === b.dataset.editarContato);
        if (await formContato(ctx, c)) recarregar();
    }));
    // Ligou, chamou no WhatsApp ou mandou e-mail: já abre o "Registrar contato" com o tipo certo.
    // WhatsApp e e-mail abrem o "Enviar mensagem" com modelos (e registram sozinhos).
    el.querySelectorAll('li[data-contato] .acoes-contato a').forEach(a => a.addEventListener('click', async e => {
        const contatoId = Number(a.closest('li[data-contato]').dataset.contato);
        const tipoInicial = a.dataset.acaoContato || 'Telefone';
        if (tipoInicial === 'WhatsApp' || tipoInicial === 'E-mail') {
            e.preventDefault();
            const c = d.contatos.find(x => x.id === contatoId);
            const { enviarMensagem } = await import('../mensagem.js?v=1');
            if (await enviarMensagem(ctx, { canal: tipoInicial === 'WhatsApp' ? 'WHATSAPP' : 'EMAIL', destino: a.dataset.destino,
                contato: { id: c.id, nome: c.nome }, org: ref })) recarregar();
            return;
        }
        setTimeout(() => registrar({ tipoInicial, contatoId }), 300);
    }));
    el.querySelectorAll('[data-corrigir]').forEach(b => b.addEventListener('click', () =>
        registrar({ registro: d.relacionamentos.find(r => String(r.id) === b.dataset.corrigir) })));
    el.querySelectorAll('[data-apagar]').forEach(b => b.addEventListener('click', async () => {
        if (!await confirmar('Apagar registro', 'O registro sai do histórico do cliente.', 'Apagar', true)) return;
        try { await api.del('/api/relacionamentos/' + b.dataset.apagar); aviso('Registro apagado.'); recarregar(); }
        catch (e) { aviso(e.message, 'erro'); }
    }));
    el.querySelector('[data-nova-op]').addEventListener('click', async () => {
        const op = await formOportunidade(ctx, { inicial: { organizacao: ref } });
        if (op) ctx.ir('oportunidade/' + op.id);
    });
    el.querySelectorAll('[data-atividade]').forEach(b => b.addEventListener('click', async () => {
        if (await formAtividade(ctx, { tipoInicial: b.dataset.atividade, vinculo: { organizacaoId: id, rotulo: o.nome } })) recarregar();
    }));
    ligarAtividades(el, ctx, d.atividades, recarregar);
    import('../anexos.js?v=1').then(m => m.blocoAnexos(el.querySelector('[data-anexos]'), ctx, { organizacaoId: id })).catch(() => {});
    el.querySelector('[data-matriz]').addEventListener('click', async () => {
        if (await formMatriz(o, d.matriz)) recarregar();
    });
    el.querySelector('[data-mesclar]')?.addEventListener('click', async () => {
        const { mesclar } = await import('../mesclar.js?v=1');
        if (await mesclar(o)) recarregar();
    });
    el.querySelector('[data-excluir]')?.addEventListener('click', async () => {
        if (!await confirmar('Excluir cliente', `Excluir "${o.nome}"? Só é possível sem contatos, oportunidades, atividades e relacionamento. Para tirar da carteira, use a situação Inativo.`, 'Excluir', true)) return;
        try { await api.del('/api/organizacoes/' + id); aviso('Cliente excluído.'); ctx.ir('relacionamento/carteira'); }
        catch (e) { aviso(e.message, 'erro'); }
    });
}

/** Escolhe (ou tira) a matriz desta empresa, buscando pelo nome. */
function formMatriz(o, atual) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Matriz de ${o.nome}</h2>
            <p class="suave">A ficha da matriz mostra as filiais e os totais do grupo.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                ${campoBusca({ nome: 'matrizId', tipo: 'organizacoes', rotulo: 'Empresa-mãe (matriz)', atual })}
                <div class="botoes">
                    ${atual ? html`<button class="botao secundario" type="button" data-tirar>Não é filial</button>` : ''}
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        ligarBuscas(el);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        el.querySelector('[data-tirar]')?.addEventListener('click', async () => {
            try { await api.put(`/api/organizacoes/${o.id}/matriz`, { matrizId: null }); fechar(); aviso('Matriz removida.'); resolve(true); }
            catch (e) { aviso(e.message, 'erro'); }
        });
        aoEnviar(el.querySelector('form'), async d => {
            if (!d.matrizId) throw new Error('Busque e escolha a matriz.');
            await api.put(`/api/organizacoes/${o.id}/matriz`, { matrizId: Number(d.matrizId) });
            fechar();
            aviso('Matriz definida.');
            resolve(true);
        });
    });
}
