// Proposta comercial pronta para imprimir ou salvar em PDF (Ctrl+P > Salvar como PDF).
import { api } from '../api.js';
import { html, montar } from '../ui.js';
import { reais, data, cnpjFmt } from '../comum.js';

export async function tela(el, ctx) {
    const id = Number(ctx.params[0]);
    const p = await api.get(`/api/oportunidades/${id}/proposta`);
    const it = p.itens;
    const parte = (titulo, x) => x ? html`
        <div class="prop-parte"><span>${titulo}</span><strong>${x.nome}</strong>
            ${x.documento ? html`<div>CNPJ ${cnpjFmt(x.documento)}</div>` : ''}
            ${x.endereco ? html`<div>${x.endereco}</div>` : ''}
            ${[x.telefone, x.email].filter(Boolean).length ? html`<div>${[x.telefone, x.email].filter(Boolean).join(' · ')}</div>` : ''}
        </div>` : html`<div class="prop-parte"><span>${titulo}</span><strong>—</strong></div>`;

    montar(el, html`
        <div class="prop-barra nao-imprimir">
            <a class="botao secundario" href="#/oportunidade/${id}">← Voltar para a oportunidade</a>
            <button class="botao" type="button" data-imprimir>Imprimir / Salvar em PDF</button>
        </div>
        <article class="proposta">
            <header class="prop-topo">
                <div class="prop-marca"><img src="/img/simbolo.svg" alt=""><div><strong>${p.fornecedor.nome}</strong>
                    ${p.fornecedor.documento ? html`<div class="suave">CNPJ ${cnpjFmt(p.fornecedor.documento)}</div>` : ''}</div></div>
                <div class="prop-num"><span>Proposta comercial</span><strong>Nº ${String(p.numero).padStart(5, '0')}</strong>
                    <div>Emissão ${data(p.emissao)} · Validade ${data(p.validade)}</div></div>
            </header>
            <h1>${p.titulo}</h1>
            <div class="prop-partes">
                ${parte('Para', p.cliente)}
                <div class="prop-parte"><span>A/C</span><strong>${p.contato || '—'}</strong>
                    <div class="suave">Consultor: ${p.vendedor}${p.vendedorEmail ? ' · ' + p.vendedorEmail : ''}</div></div>
            </div>
            ${it.itens.length ? html`
                <div class="tabela-rolagem prop-itens"><table>
                    <thead><tr><th>Item</th><th class="num">Qtd.</th><th class="num">Mensal unit.</th><th class="num">Desc.</th><th class="num">Mensal</th><th class="num">Instalação</th></tr></thead>
                    <tbody>${it.itens.map(i => html`
                        <tr><td>${i.descricao}</td><td class="num">${Number(i.quantidade).toLocaleString('pt-BR')}</td>
                            <td class="num">${reais(i.precoMensal)}</td><td class="num">${Number(i.descontoPct) ? Number(i.descontoPct).toLocaleString('pt-BR') + '%' : '—'}</td>
                            <td class="num">${reais(i.totalMensal)}</td><td class="num">${reais(i.totalInstalacao)}</td></tr>`)}</tbody>
                </table></div>
                <div class="prop-totais">
                    <div><span>Mensalidade</span><strong>${reais(it.mensalidade)}</strong></div>
                    <div><span>Instalação</span><strong>${reais(it.instalacao)}</strong></div>
                    <div><span>Prazo</span><strong>${it.prazoMeses} meses</strong></div>
                    <div class="prop-total"><span>Valor total do contrato</span><strong>${reais(it.valorTotal)}</strong></div>
                </div>` : html`<p class="suave">Esta oportunidade ainda não tem itens. Volte e adicione os produtos da proposta.</p>`}
            <footer class="prop-rodape">${p.observacao}</footer>
        </article>`);
    el.querySelector('[data-imprimir]').addEventListener('click', () => window.print());
}
