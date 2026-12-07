// Ficha da oportunidade: etapas, ganhar/perder, atividades e histórico.
import { api } from '../api.js';
import { html, montar, aviso, dataHora, modal, aoEnviar } from '../ui.js';
import { temModulo } from '../perfil.js';
import {
    reais, data, seloStatus, formOportunidade, formAtividade, formPerder, listaAtividades, ligarAtividades,
    confirmar, gerencia, diasDesde, camposDe, mostrarCampos, campoOp,
} from '../comum.js';

export async function tela(el, ctx) {
    const id = Number(ctx.params[0]);
    const [d, defs, itens, nomesCampos] = await Promise.all([api.get('/api/oportunidades/' + id), camposDe('OPORTUNIDADE'),
        temModulo('propostas') ? api.get('/api/oportunidades/' + id + '/itens') : null, api.get('/api/funil/etapas/campos').catch(() => [])]);
    const o = d.oportunidade;
    const aberta = o.status === 'ABERTA';
    const idxAtual = d.etapas.findIndex(e => e.id === o.etapa.id);
    const pendentes = d.atividades.filter(a => !a.concluida);
    const feitas = d.atividades.filter(a => a.concluida);

    montar(el, html`
        <a class="voltar" href="#/pipeline">← Pipeline</a>
        <div class="cartao">
            <div class="cabecalho" style="margin-bottom:0">
                <div>
                    <div class="titulo-ficha"><h1>${o.titulo}</h1>${seloStatus(o.status)}
                        ${o.esfriando ? html`<span class="selo frio" title="Sem atividade há ${o.diasSemAtividade} dia(s)">Esfriando · ${o.diasSemAtividade} dias</span>` : ''}</div>
                    <div class="valor-grande" style="margin-top:6px">${reais(o.valor)}</div>
                    ${o.organizacao ? html`<a href="#/organizacao/${o.organizacao.id}">${o.organizacao.nome}</a>` : ''}
                </div>
                <div class="acoes-ficha">
                    ${aberta ? html`
                        <button class="botao" type="button" data-ganhar>Ganhou</button>
                        <button class="botao perigo" type="button" data-perder>Perdeu</button>` : html`
                        <button class="botao secundario" type="button" data-reabrir>Reabrir</button>`}
                    <button class="botao secundario" type="button" data-editar>Editar</button>
                    ${gerencia(ctx) ? html`<button class="botao secundario" type="button" data-excluir>Excluir</button>` : ''}
                </div>
            </div>
            <div class="trilha-etapas" role="group" aria-label="Etapas do funil">
                ${d.etapas.map((e, i) => html`
                    <button type="button" data-etapa="${e.id}" class="${i === idxAtual ? 'atual' : i < idxAtual ? 'passou' : ''}"
                            ${!aberta || i === idxAtual ? 'disabled' : ''} title="${aberta && i !== idxAtual ? 'Mover para ' + e.nome : e.nome}"
                            ${i === idxAtual ? html`aria-current="step"` : ''}>${e.nome}</button>`)}
            </div>
            <p class="suave pequeno" style="margin:6px 0 0">
                ${aberta ? `Nesta etapa há ${diasDesde(o.etapaDesde)} dia(s) · última atividade ${o.diasSemAtividade === 0 ? 'hoje' : `há ${o.diasSemAtividade} dia(s)`}. Clique em outra etapa para mover.`
                    : o.status === 'GANHA' ? `Ganha em ${dataHora(o.fechadaEm)}.`
                    : `Perdida em ${dataHora(o.fechadaEm)}. Motivo: ${o.motivoPerda || '—'}${o.detalhePerda ? ' — ' + o.detalhePerda : ''}`}
            </p>
            ${aberta ? playbook(d.etapas, idxAtual, nomesCampos) : ''}
        </div>

        <div class="ficha">
            <div>
                ${itens ? html`<section class="cartao">
                    <div class="cabecalho" style="margin-bottom:8px"><h2 style="margin:0">Proposta</h2>
                        <div class="acoes-ficha">
                            ${aberta ? html`<button class="botao secundario mini" type="button" data-itens>${itens.itens.length ? 'Editar itens' : '+ Itens da proposta'}</button>` : ''}
                            ${o.aprovacao === 'PENDENTE' || o.aprovacao === 'RECUSADA'
                                ? html`<button class="botao mini" type="button" disabled title="Aguardando a aprovação do desconto">Gerar proposta (PDF)</button>`
                                : html`<a class="botao mini" href="#/proposta/${id}">Gerar proposta (PDF)</a>`}
                        </div></div>
                    ${quadroAprovacao(o, ctx)}
                    ${tabelaItens(itens)}
                </section>` : ''}
                <section class="cartao" data-anexos></section>
                <section class="cartao">
                    <h2>Atividades</h2>
                    <div class="registrar">
                        <button class="botao secundario mini" type="button" data-registrar="TAREFA">+ Tarefa</button>
                        <button class="botao secundario mini" type="button" data-registrar="LIGACAO">+ Ligação</button>
                        <button class="botao secundario mini" type="button" data-registrar="REUNIAO">+ Reunião</button>
                        <button class="botao secundario mini" type="button" data-registrar="NOTA">+ Nota</button>
                    </div>
                    <h3 class="pequeno suave" style="margin-top:16px">PENDENTES</h3>
                    ${listaAtividades(pendentes, { vazio: 'Nenhuma pendência. Agende o próximo passo.' })}
                    <h3 class="pequeno suave" style="margin-top:20px">FEITAS</h3>
                    ${listaAtividades(feitas, { vazio: 'Nada registrado ainda.' })}
                </section>
            </div>
            <aside class="lado">
                <section class="cartao">
                    <h3>Dados</h3>
                    <dl class="dados">
                        <div><dt>Etapa</dt><dd>${o.etapa.nome} · chance ${o.probabilidade}%</dd></div>
                        ${aberta ? html`<div><dt><label for="op-cat">Previsão de vendas</label></dt><dd>
                            <select id="op-cat" data-categoria class="mini">${Object.entries(CATEGORIAS).map(([k, n]) => html`
                                <option value="${k}" ${k === o.categoria ? 'selected' : ''}>${n}</option>`)}</select></dd></div>` : ''}
                        ${campoOp('produto').visivel || (campoOp('tipo').visivel && o.tipo) ? html`
                            <div><dt>${campoOp('produto').visivel ? campoOp('produto').rotulo : campoOp('tipo').rotulo}</dt><dd>${campoOp('produto').visivel ? o.produto || '—' : ''}${o.tipo && campoOp('tipo').visivel ? html` <span class="selo">${o.tipo}</span>` : ''}</dd></div>` : ''}
                        ${['mensalidade', 'instalacao'].filter(k => campoOp(k).visivel && o[k] != null).map(k => html`
                            <div><dt>${campoOp(k).rotulo}</dt><dd>${reais(o[k])}</dd></div>`)}
                        ${o.codigoExterno ? html`<div><dt>Código externo</dt><dd>${o.codigoExterno}</dd></div>` : ''}
                        ${o.leadId ? html`<div><dt>Origem no CRM</dt><dd>Gerada a partir de um lead</dd></div>` : ''}
                        <div><dt>Responsável</dt><dd>${o.responsavel.nome}</dd></div>
                        <div><dt>Contato</dt><dd>${o.contato ? html`<a href="#/contato/${o.contato.id}">${o.contato.nome}</a>` : '—'}</dd></div>
                        <div><dt>Empresa</dt><dd>${o.organizacao ? html`<a href="#/organizacao/${o.organizacao.id}">${o.organizacao.nome}</a>` : '—'}</dd></div>
                        <div><dt>Previsão de fechamento</dt><dd class="${o.previsaoVencida ? 'atrasada' : ''}">${data(o.previsaoFechamento)}${o.previsaoVencida ? html` <span class="selo vermelho">vencida</span>` : ''}</dd></div>
                        <div><dt>Origem</dt><dd>${o.origem || '—'}</dd></div>
                        ${mostrarCampos(defs, o.extras)}
                        <div><dt>Criada em</dt><dd>${dataHora(o.criadoEm)}</dd></div>
                    </dl>
                </section>
                <section class="cartao">
                    <h3>Histórico</h3>
                    <ul class="historico">
                        ${d.historico.map(h => html`<li>${h.texto}<div class="meta">${h.usuario.nome} · ${dataHora(h.criadoEm)}</div></li>`)}
                    </ul>
                </section>
            </aside>
        </div>`);

    const recarregar = () => tela(el, ctx);
    el.querySelector('[data-categoria]')?.addEventListener('change', async e => {
        try { await api.put(`/api/oportunidades/${id}/categoria`, { categoria: e.target.value }); aviso('Previsão atualizada.'); }
        catch (err) { aviso(err.message, 'erro'); }
        recarregar();
    });
    el.querySelectorAll('[data-decidir]').forEach(b => b.addEventListener('click', async () => {
        const aprovar = b.dataset.decidir === 'sim';
        const observacao = el.querySelector('#ap-obs')?.value || '';
        try {
            await api.post(`/api/oportunidades/${id}/aprovacao`, { aprovar, observacao });
            aviso(aprovar ? 'Desconto aprovado.' : 'Desconto recusado.');
            recarregar();
        } catch (err) { aviso(err.message, 'erro'); }
    }));
    import('../anexos.js?v=1').then(m => m.blocoAnexos(el.querySelector('[data-anexos]'), ctx, { oportunidadeId: id })).catch(() => {});
    el.querySelector('[data-itens]')?.addEventListener('click', async () => { if (await editarItens(id, itens)) recarregar(); });
    const acao = (seletor, fn) => el.querySelector(seletor)?.addEventListener('click', async ev => {
        ev.currentTarget.disabled = true;
        try { await fn(); } catch (e) { aviso(e.message, 'erro'); }
        recarregar();
    });
    acao('[data-ganhar]', async () => { await api.post(`/api/oportunidades/${id}/ganhar`); aviso('Venda ganha. Parabéns!'); });
    acao('[data-reabrir]', async () => { await api.post(`/api/oportunidades/${id}/reabrir`); aviso('Oportunidade reaberta.'); });
    el.querySelector('[data-perder]')?.addEventListener('click', async () => {
        if (await formPerder(o)) { aviso('Marcada como perdida.'); recarregar(); }
    });
    el.querySelector('[data-editar]').addEventListener('click', async () => {
        if (await formOportunidade(ctx, { op: o, etapas: d.etapas })) recarregar();
    });
    el.querySelector('[data-excluir]')?.addEventListener('click', async () => {
        if (!await confirmar('Excluir oportunidade', `"${o.titulo}" e o histórico dela serão apagados. As atividades continuam, sem o vínculo.`, 'Excluir', true)) return;
        try { await api.del('/api/oportunidades/' + id); aviso('Oportunidade excluída.'); ctx.ir('oportunidades'); }
        catch (e) { aviso(e.message, 'erro'); }
    });
    el.querySelectorAll('[data-etapa]').forEach(b => b.addEventListener('click', async () => {
        const etapaId = Number(b.dataset.etapa);
        try { await api.post(`/api/oportunidades/${id}/etapa`, { etapaId }); aviso('Etapa atualizada.'); }
        catch (e) {
            aviso(e.message, 'erro');
            // Faltam campos obrigatórios: abre a edição já com a etapa nova escolhida.
            if (e.status === 422 && await formOportunidade(ctx, { op: o, etapas: d.etapas, inicial: { etapaId } })) aviso('Etapa atualizada.');
        }
        recarregar();
    }));
    el.querySelectorAll('[data-registrar]').forEach(b => b.addEventListener('click', async () => {
        const r = await formAtividade(ctx, { tipoInicial: b.dataset.registrar, vinculo: { oportunidadeId: id, rotulo: o.titulo } });
        if (r) recarregar();
    }));
    ligarAtividades(el, ctx, d.atividades, recarregar);
}

const CATEGORIAS = { PIPELINE: 'Pipeline', MELHOR_CASO: 'Melhor caso', COMPROMISSO: 'Compromisso', OMITIDA: 'Fora da previsão' };
const pct = v => String(Number(v)).replace('.', ',') + '%';

/** Desconto acima do limite: aguardando (gestão decide aqui), recusado ou aprovado. */
function quadroAprovacao(o, ctx) {
    if (!o.aprovacao) return '';
    if (o.aprovacao === 'APROVADA') {
        return html`<div class="aprovacao ok">✓ Desconto de até ${pct(o.aprovacaoDesconto)} aprovado${o.aprovacaoObs ? ': ' + o.aprovacaoObs : '.'}</div>`;
    }
    if (o.aprovacao === 'RECUSADA') {
        return html`<div class="aprovacao recusada"><strong>Desconto de ${pct(o.aprovacaoDesconto)} recusado.</strong>
            ${o.aprovacaoObs ? html` Motivo: ${o.aprovacaoObs}.` : ''} Ajuste os itens da proposta para gerar o PDF.</div>`;
    }
    return html`<div class="aprovacao pendente">
        <div><strong>Desconto de ${pct(o.aprovacaoDesconto)} aguardando aprovação.</strong>
            Passou do limite de quem montou a proposta; o PDF sai depois de aprovado.</div>
        ${gerencia(ctx) ? html`<div class="decidir">
            <input id="ap-obs" maxlength="300" placeholder="Observação (obrigatória para recusar)" aria-label="Observação da aprovação">
            <button class="botao mini" type="button" data-decidir="sim">Aprovar</button>
            <button class="botao perigo mini" type="button" data-decidir="nao">Recusar</button></div>` : ''}
    </div>`;
}

/** Playbook da etapa atual e o que a próxima etapa exige. */
function playbook(etapas, idx, nomesCampos) {
    const atual = etapas[idx], prox = etapas[idx + 1];
    const exige = (prox?.camposObrigatorios || []).map(k => nomesCampos.find(c => c.chave === k)?.nome || k);
    if (!atual?.playbook && !exige.length) return '';
    return html`<div class="playbook">
        ${atual.playbook ? html`<div><strong>Playbook · ${atual.nome}</strong><p>${atual.playbook}</p></div>` : ''}
        ${exige.length ? html`<div class="pequeno"><strong>Para avançar para "${prox.nome}":</strong> ${exige.join(', ')}.</div>` : ''}
    </div>`;
}

function tabelaItens(it) {
    if (!it.itens.length) return html`<p class="suave">Sem itens. Adicione os produtos do Portfólio para montar a proposta e calcular os valores.</p>`;
    return html`<div class="tabela-rolagem"><table>
        <thead><tr><th>Item</th><th class="num">Qtd.</th><th class="num">Mensal</th><th class="num opcional">Instalação</th></tr></thead>
        <tbody>${it.itens.map(i => html`<tr><td>${i.descricao}${Number(i.descontoPct) ? html` <span class="selo">-${Number(i.descontoPct).toLocaleString('pt-BR')}%</span>` : ''}</td>
            <td class="num">${Number(i.quantidade).toLocaleString('pt-BR')}</td><td class="num">${reais(i.totalMensal)}</td><td class="num opcional">${reais(i.totalInstalacao)}</td></tr>`)}</tbody>
    </table></div>
    <p class="pequeno" style="margin:8px 0 0"><strong>${reais(it.mensalidade)}</strong>/mês × ${it.prazoMeses} meses + ${reais(it.instalacao)} de instalação = <strong>${reais(it.valorTotal)}</strong></p>`;
}

/** Editor dos itens da proposta: produto do catálogo (preço de tabela) ou item avulso, com total ao vivo. */
async function editarItens(id, atual) {
    const produtos = await api.get('/api/produtos');
    const vazio = () => ({ produtoId: null, descricao: '', quantidade: 1, precoMensal: 0, precoInstalacao: 0, descontoPct: 0 });
    const linhas = atual.itens.map(i => ({ produtoId: i.produtoId, descricao: i.descricao, quantidade: Number(i.quantidade),
        precoMensal: Number(i.precoMensal), precoInstalacao: Number(i.precoInstalacao), descontoPct: Number(i.descontoPct) }));
    if (!linhas.length) linhas.push(vazio());
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Itens da proposta</h2>
            <form novalidate class="editor-itens">
                <div class="erro-form" role="alert"></div>
                <div data-linhas></div>
                <button class="botao secundario mini" type="button" data-add>+ Item</button>
                <button class="botao secundario mini" type="button" data-da-tabela>+ Da tabela de preço</button>
                <div class="painel-tabela" data-painel-tabela hidden></div>
                <div class="grade-2 compacta" style="margin-top:12px">
                    <div class="campo"><label for="it-prazo">Prazo do contrato (meses)</label><input id="it-prazo" type="number" min="1" max="120" value="${atual.prazoMeses || 12}"></div>
                    <div class="campo"><span class="rotulo">Total</span><strong data-total></strong></div>
                </div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar e recalcular valores</button>
                </div>
            </form>`);
        el.querySelector('.modal').classList.add('largo');
        const caixa = el.querySelector('[data-linhas]');
        const num = v => { const s = String(v ?? '').trim(); const n = Number(s.includes(',') ? s.replace(/\./g, '').replace(',', '.') : s); return Number.isFinite(n) ? n : 0; };
        const ler = () => caixa.querySelectorAll('.linha-item').forEach((l, i) => {
            const pid = l.querySelector('[data-produto]').value;
            linhas[i] = { produtoId: pid ? Number(pid) : null, descricao: l.querySelector('[data-desc]').value,
                quantidade: num(l.querySelector('[data-qtd]').value), precoMensal: num(l.querySelector('[data-mens]').value),
                precoInstalacao: num(l.querySelector('[data-inst]').value), descontoPct: num(l.querySelector('[data-desco]').value) };
        });
        const total = () => {
            const prazo = Number(el.querySelector('#it-prazo').value) || 12;
            const m = linhas.reduce((s, x) => s + x.quantidade * x.precoMensal * (1 - x.descontoPct / 100), 0);
            const ins = linhas.reduce((s, x) => s + x.quantidade * x.precoInstalacao, 0);
            el.querySelector('[data-total]').textContent = reais(m) + '/mês · ' + reais(m * prazo + ins) + ' no contrato';
        };
        const desenhar = () => {
            montar(caixa, html`${linhas.map((x, i) => html`
                <div class="linha-item">
                    <div class="campo"><label>Produto</label><select data-produto><option value="">Item avulso</option>
                        ${produtos.map(p => html`<option value="${p.id}" ${p.id === x.produtoId ? 'selected' : ''}>${p.nome}</option>`)}</select></div>
                    <div class="campo"><label>Descrição</label><input data-desc maxlength="160" value="${x.descricao || ''}"></div>
                    <div class="campo"><label>Qtd.</label><input data-qtd inputmode="decimal" value="${x.quantidade}"></div>
                    <div class="campo"><label>Mensal (R$)</label><input data-mens inputmode="decimal" value="${x.precoMensal}"></div>
                    <div class="campo"><label>Instalação</label><input data-inst inputmode="decimal" value="${x.precoInstalacao}"></div>
                    <div class="campo"><label>Desc. %</label><input data-desco inputmode="decimal" value="${x.descontoPct}"></div>
                    <button class="botao perigo mini" type="button" data-rem="${i}" aria-label="Remover item">×</button>
                </div>`)}`);
            total();
        };
        caixa.addEventListener('input', () => { ler(); total(); });
        el.querySelector('#it-prazo').addEventListener('input', total);
        caixa.addEventListener('change', e => {
            const sel = e.target.closest('[data-produto]');
            if (!sel) return;
            ler();
            const i = [...caixa.querySelectorAll('[data-produto]')].indexOf(sel);
            const p = produtos.find(x => String(x.id) === sel.value);
            if (p) Object.assign(linhas[i], { descricao: p.nome, precoMensal: Number(p.precoMensal || 0), precoInstalacao: Number(p.precoInstalacao || 0) });
            desenhar();
        });
        caixa.addEventListener('click', e => {
            const b = e.target.closest('[data-rem]');
            if (!b) return;
            ler(); linhas.splice(Number(b.dataset.rem), 1); desenhar();
        });
        el.querySelector('[data-add]').addEventListener('click', () => { ler(); linhas.push(vazio()); desenhar(); });
        el.querySelector('[data-da-tabela]').addEventListener('click', () => {
            const painel = el.querySelector('[data-painel-tabela]');
            painel.hidden = !painel.hidden;
            if (!painel.hidden) escolherDaTabela(painel, item => {
                ler();
                const unica = linhas.length === 1 && !linhas[0].produtoId && !linhas[0].descricao.trim() && !linhas[0].precoMensal;
                if (unica) linhas.splice(0, 1);
                linhas.push({ ...vazio(), ...item });
                desenhar();
                aviso('Item adicionado: ' + item.descricao);
            }).catch(e => aviso(e.message, 'erro'));
        });
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(el.querySelector('form'), async () => {
            ler();
            await api.put('/api/oportunidades/' + id + '/itens', {
                prazoMeses: Number(el.querySelector('#it-prazo').value) || 12,
                itens: linhas.filter(x => x.produtoId || x.descricao.trim()),
            });
            fechar();
            aviso('Proposta atualizada.');
            resolve(true);
        });
        desenhar();
    });
}

/**
 * Painel "Da tabela de preço" no editor de itens: escolhe a tabela, qual coluna é o preço mensal
 * (e a instalação) e clica na linha. As colunas de texto viram a descrição do item.
 */
async function escolherDaTabela(painel, adicionar) {
    const { numero, formatar } = await import('./tabelas-preco.js?v=1');
    const tabelas = await api.get('/api/tabelas-preco');
    if (!tabelas.length) {
        montar(painel, html`<p class="suave">Nenhuma tabela de preço cadastrada. Crie em Portfólio › Tabelas de preço.</p>`);
        return;
    }
    const estado = { t: null, q: '', mensal: null, inst: '' };
    const carregar = async id => {
        estado.t = await api.get('/api/tabelas-preco/' + id);
        const nums = estado.t.colunas.map((c, i) => ({ ...c, i })).filter(c => c.tipo === 'MOEDA' || c.tipo === 'NUMERO');
        estado.mensal = nums.find(c => !/instala/i.test(c.nome))?.i ?? nums[0]?.i ?? null;
        const inst = nums.find(c => /instala/i.test(c.nome));
        estado.inst = inst ? String(inst.i) : '';
        estado.q = '';
        desenhar();
    };
    const desenhar = () => {
        const t = estado.t;
        const nums = t.colunas.map((c, i) => ({ ...c, i })).filter(c => c.tipo !== 'TEXTO');
        const q = estado.q.trim().toLowerCase();
        const visiveis = t.linhas.map((l, i) => ({ l, i })).filter(({ l }) => !q || l.some(c => c.toLowerCase().includes(q))).slice(0, 200);
        montar(painel, html`
            <div class="grade-3 compacta">
                <div class="campo"><label for="dt-tab">Tabela</label><select id="dt-tab">${tabelas.map(x => html`<option value="${x.id}" ${x.id === t.id ? 'selected' : ''}>${x.nome}</option>`)}</select></div>
                <div class="campo"><label for="dt-mens">Coluna do preço mensal</label><select id="dt-mens">
                    ${nums.length ? nums.map(c => html`<option value="${c.i}" ${c.i === estado.mensal ? 'selected' : ''}>${c.nome}</option>`) : html`<option value="">(sem coluna de valor)</option>`}</select></div>
                <div class="campo"><label for="dt-inst">Coluna da instalação</label><select id="dt-inst"><option value="">Nenhuma</option>
                    ${nums.map(c => html`<option value="${c.i}" ${String(c.i) === estado.inst ? 'selected' : ''}>${c.nome}</option>`)}</select></div>
            </div>
            <input type="search" id="dt-q" placeholder="Buscar linha" aria-label="Buscar linha da tabela" value="${estado.q}" style="margin-bottom:8px">
            <div class="tabela-rolagem painel-tabela-linhas"><table class="tabela-preco">
                <thead><tr>${t.colunas.map(c => html`<th class="${c.tipo === 'TEXTO' ? '' : 'num'}">${c.nome}</th>`)}<th></th></tr></thead>
                <tbody>${visiveis.map(({ l, i }) => html`<tr>
                    ${t.colunas.map((c, j) => html`<td class="${c.tipo === 'TEXTO' ? '' : 'num'}">${formatar(l[j], c.tipo)}</td>`)}
                    <td><button class="botao mini" type="button" data-usar="${i}">Adicionar</button></td></tr>`)}</tbody>
            </table></div>`);
        painel.querySelector('#dt-tab').addEventListener('change', e => carregar(e.target.value).catch(err => aviso(err.message, 'erro')));
        painel.querySelector('#dt-mens').addEventListener('change', e => { estado.mensal = e.target.value === '' ? null : Number(e.target.value); });
        painel.querySelector('#dt-inst').addEventListener('change', e => { estado.inst = e.target.value; });
        painel.querySelector('#dt-q').addEventListener('input', e => {
            estado.q = e.target.value; desenhar();
            const c = painel.querySelector('#dt-q'); c.focus(); c.setSelectionRange(c.value.length, c.value.length);
        });
        painel.querySelectorAll('[data-usar]').forEach(b => b.addEventListener('click', () => {
            const l = t.linhas[Number(b.dataset.usar)];
            const textos = t.colunas.map((c, j) => (c.tipo === 'TEXTO' ? l[j] : '')).filter(Boolean);
            const descricao = (textos.join(' · ') || t.nome).slice(0, 160);
            adicionar({
                descricao,
                precoMensal: estado.mensal == null ? 0 : numero(l[estado.mensal]) ?? 0,
                precoInstalacao: estado.inst === '' ? 0 : numero(l[Number(estado.inst)]) ?? 0,
            });
        }));
    };
    await carregar(tabelas[0].id);
}
