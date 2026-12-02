// Configurações > Integrações: chaves de API e instruções para conectar outro CRM.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso, dataHora } from '../ui.js';
import { confirmar, mostrarLayout, LAYOUT_INTEGRACAO } from '../comum.js';

export async function tela(el, ctx) {
    const chaves = await api.get('/api/chaves');
    const base = location.origin + '/api/integracao/v1';
    const exemploLead = JSON.stringify([{
        codigoExterno: 'ID-NO-OUTRO-CRM-123', razaoSocial: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90',
        contatoNome: 'Joana Lima', telefone: '(11) 99999-0000', interesse: 'Link dedicado', status: 'Novo',
        origem: 'Site', responsavel: ctx.eu.usuario.email,
    }], null, 2);
    const exemploOp = JSON.stringify([{
        codigoExterno: 'OP-123', empresa: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90', produto: 'Link dedicado',
        tipo: 'Nova venda', etapa: 'Proposta', status: 'Aberta', mensalidade: 1200, instalacao: 500, valor: 14900,
        previsaoFechamento: '2026-12-31',
    }], null, 2);

    montar(el, html`
        <div class="grade-2" style="align-items:start">
            <section class="cartao">
                <div class="cabecalho" style="margin-bottom:8px">
                    <h2 style="margin:0">Chaves de API</h2>
                    <button class="botao" type="button" data-gerar>Gerar chave</button>
                </div>
                <p class="suave pequeno">Cada sistema que vai mandar dados (outro CRM, uma automação) usa uma chave. Ela só grava na sua empresa e pode ser revogada a qualquer momento.</p>
                ${chaves.length ? html`<div class="tabela-rolagem"><table>
                    <thead><tr><th>Nome</th><th>Chave</th><th class="opcional">Último uso</th><th>Situação</th><th></th></tr></thead>
                    <tbody>${chaves.map(c => html`
                        <tr>
                            <td><strong>${c.nome}</strong><div class="suave pequeno">por ${c.criadoPor.nome} em ${dataHora(c.criadoEm)}</div></td>
                            <td><code>${c.prefixo}…</code></td>
                            <td class="opcional">${c.ultimoUso ? dataHora(c.ultimoUso) : html`<span class="suave">nunca</span>`}</td>
                            <td>${c.revogada ? html`<span class="selo cinza">Revogada</span>` : html`<span class="selo verde">Ativa</span>`}</td>
                            <td>${c.revogada ? '' : html`<button class="botao perigo mini" type="button" data-revogar="${c.id}">Revogar</button>`}</td>
                        </tr>`)}</tbody>
                </table></div>` : html`<p class="suave">Nenhuma chave ainda. Gere uma quando for conectar outro sistema.</p>`}
            </section>
            <section class="cartao">
                <h2>Sem API? Use planilha</h2>
                <p class="suave pequeno">Exporte do outro sistema (ou do Excel) em CSV e use <strong>Importar planilha</strong> na aba CRM. A regra é a mesma da API: o código externo evita duplicar.</p>
                <div class="acoes-ficha">
                    <a class="botao secundario" href="#/visao-geral/leads">Importar leads</a>
                    <a class="botao secundario" href="#/visao-geral/oportunidades">Importar oportunidades</a>
                </div>
            </section>
        </div>

        <section class="cartao">
            <h2>Como conectar outro CRM</h2>
            <ol class="passos-api">
                <li>Gere uma chave acima e guarde em lugar seguro (ela aparece uma vez só).</li>
                <li>Envie os registros em lote (até 500 por chamada), com o cabeçalho <code>X-Api-Key: vtk_...</code>.</li>
                <li>Mande sempre o <code>codigoExterno</code> (o id do registro no outro CRM): se já existir, o Vantia atualiza; se não, cria. Campo que não vier mantém o valor atual.</li>
                <li>A resposta diz, linha a linha, o que foi criado, atualizado ou deu erro. Um erro não impede as outras linhas.</li>
            </ol>
            <div class="tabela-rolagem"><table>
                <thead><tr><th>Método</th><th>Endereço</th><th>Para quê</th></tr></thead>
                <tbody>
                    <tr><td><code>GET</code></td><td><code>${base}/ping</code></td><td>Testar a chave (devolve o nome da empresa).</td></tr>
                    <tr><td><code>POST</code></td><td><code>${base}/leads</code></td><td>Criar/atualizar leads. <button class="link" type="button" data-campos="leads">Campos (${LAYOUT_INTEGRACAO.leads.length})</button></td></tr>
                    <tr><td><code>POST</code></td><td><code>${base}/oportunidades</code></td><td>Criar/atualizar oportunidades. <button class="link" type="button" data-campos="oportunidades">Campos (${LAYOUT_INTEGRACAO.oportunidades.length})</button></td></tr>
                </tbody>
            </table></div>
            <div class="grade-2" style="margin-top:16px">
                <div><h3>Exemplo: leads</h3><pre class="codigo">curl -X POST ${base}/leads \\
  -H "X-Api-Key: SUA_CHAVE" \\
  -H "Content-Type: application/json" \\
  -d '${exemploLead}'</pre></div>
                <div><h3>Exemplo: oportunidades</h3><pre class="codigo">curl -X POST ${base}/oportunidades \\
  -H "X-Api-Key: SUA_CHAVE" \\
  -H "Content-Type: application/json" \\
  -d '${exemploOp}'</pre></div>
            </div>
            <p class="suave pequeno">Empresa é achada pelo CNPJ (ou nome) e cadastrada se não existir. Etapa é o nome de uma etapa do funil. Responsável é o e-mail de um usuário (vazio = quem criou a chave). Números aceitam "1.200,50" ou 1200.5; datas, "31/12/2026" ou "2026-12-31".</p>
        </section>`);

    const recarregar = () => tela(el, ctx);
    el.querySelectorAll('[data-campos]').forEach(b => b.addEventListener('click', () => mostrarLayout(b.dataset.campos)));
    el.querySelectorAll('[data-revogar]').forEach(b => b.addEventListener('click', async () => {
        const c = chaves.find(x => String(x.id) === b.dataset.revogar);
        if (!await confirmar('Revogar chave', `A chave "${c.nome}" para de funcionar na hora. O sistema que a usa não conseguirá mais enviar dados.`, 'Revogar', true)) return;
        try { await api.del('/api/chaves/' + c.id); aviso('Chave revogada.'); recarregar(); }
        catch (e) { aviso(e.message, 'erro'); }
    }));
    el.querySelector('[data-gerar]').addEventListener('click', () => {
        const { el: m, fechar } = modal(html`
            <h2>Gerar chave de API</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="ch-nome">Nome</label><input id="ch-nome" name="nome" maxlength="80" required placeholder="Ex.: RD Station, Pipedrive, Planilha automática">
                    <div class="dica">Para você saber depois qual sistema usa esta chave.</div></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Gerar</button>
                </div>
            </form>`);
        aoEnviar(m.querySelector('form'), async d => {
            const r = await api.post('/api/chaves', d);
            fechar();
            const { el: s } = modal(html`
                <h2>Chave gerada</h2>
                <p>Copie agora e guarde em lugar seguro. <strong>Ela não aparece de novo.</strong></p>
                <div class="senha-mostrada" style="font-size:14px;word-break:break-all">${r.segredo}</div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-copiar>Copiar</button>
                    <button class="botao" type="button" data-fechar>Pronto, guardei</button>
                </div>`);
            s.querySelector('[data-copiar]').addEventListener('click', async () => {
                try { await navigator.clipboard.writeText(r.segredo); aviso('Chave copiada.'); }
                catch { aviso('Não deu para copiar. Selecione a chave e copie.', 'erro'); }
            });
            s.querySelector('[data-fechar]').addEventListener('click', recarregar);
        });
    });
}
