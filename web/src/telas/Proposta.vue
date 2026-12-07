<!-- Proposta comercial (#/proposta/{id da oportunidade}) pronta para imprimir ou salvar em PDF
     (Ctrl+P > Salvar como PDF). (de telas/proposta.js) -->
<script setup>
import { api } from '@/api.js';
import { reais, data, cnpjFmt } from '@/util/formato.js';

const props = defineProps({ params: { type: Array, default: () => [] } });

const id = Number(props.params[0]);
const p = await api.get(`/api/oportunidades/${id}/proposta`);
const it = p.itens;
// A proposta se adapta ao que está sendo vendido: só mensalidade, só venda avulsa (pagamento único) ou os dois.
const temMensal = it.itens.some(i => Number(i.precoMensal) > 0);
const temUnico = it.itens.some(i => Number(i.precoInstalacao) > 0) || !temMensal;
const temDesconto = it.itens.some(i => Number(i.descontoPct) > 0);
// "Instalação" quando todo valor único acompanha uma mensalidade; senão há venda avulsa no meio.
const rotuloUnico = it.itens.every(i => !(Number(i.precoInstalacao) > 0) || Number(i.precoMensal) > 0) ? 'Instalação' : 'Pagamento único';
const cli = p.cliente;
const contatosCliente = cli ? [cli.telefone, cli.email].filter(Boolean) : [];

const numeroBr = n => Number(n).toLocaleString('pt-BR');
const imprimir = () => window.print();
</script>

<template>
    <div class="prop-barra nao-imprimir">
        <a class="botao secundario" :href="'#/oportunidade/' + id">← Voltar para a oportunidade</a>
        <button class="botao" type="button" @click="imprimir">Imprimir / Salvar em PDF</button>
    </div>
    <article class="proposta">
        <header class="prop-topo">
            <div class="prop-marca"><img src="/img/simbolo.svg" alt=""><div><strong>{{ p.fornecedor.nome }}</strong>
                <div v-if="p.fornecedor.documento" class="suave">CNPJ {{ cnpjFmt(p.fornecedor.documento) }}</div></div></div>
            <div class="prop-num"><span>Proposta comercial</span><strong>Nº {{ String(p.numero).padStart(5, '0') }}</strong>
                <div>Emissão {{ data(p.emissao) }} · Validade {{ data(p.validade) }}</div></div>
        </header>
        <h1>{{ p.titulo }}</h1>
        <div class="prop-partes">
            <div v-if="cli" class="prop-parte"><span>Para</span><strong>{{ cli.nome }}</strong>
                <div v-if="cli.documento">CNPJ {{ cnpjFmt(cli.documento) }}</div>
                <div v-if="cli.endereco">{{ cli.endereco }}</div>
                <div v-if="contatosCliente.length">{{ contatosCliente.join(' · ') }}</div>
            </div>
            <div v-else class="prop-parte"><span>Para</span><strong>—</strong></div>
            <div class="prop-parte"><span>A/C</span><strong>{{ p.contato || '—' }}</strong>
                <div class="suave">Consultor: {{ p.vendedor }}{{ p.vendedorEmail ? ' · ' + p.vendedorEmail : '' }}</div></div>
        </div>
        <template v-if="it.itens.length">
            <div class="tabela-rolagem prop-itens"><table>
                <thead><tr><th>Item</th><th class="num">Qtd.</th><th class="num">Preço unit.</th><th v-if="temDesconto" class="num">Desc.</th><th v-if="temMensal" class="num">Mensal</th><th v-if="temUnico" class="num">{{ temMensal ? rotuloUnico : 'Total' }}</th></tr></thead>
                <tbody>
                    <tr v-for="(i, n) in it.itens" :key="n"><td>{{ i.descricao }}</td><td class="num">{{ numeroBr(i.quantidade) }}</td>
                        <td class="num"><template v-if="Number(i.precoMensal)">{{ reais(i.precoMensal) }}<span v-if="temUnico" class="suave pequeno"> /mês</span></template><template v-else>{{ reais(i.precoInstalacao) }}</template></td>
                        <td v-if="temDesconto" class="num">{{ Number(i.descontoPct) ? numeroBr(i.descontoPct) + '%' : '—' }}</td>
                        <td v-if="temMensal" class="num">{{ Number(i.precoMensal) ? reais(i.totalMensal) : '—' }}</td><td v-if="temUnico" class="num">{{ Number(i.totalInstalacao) ? reais(i.totalInstalacao) : '—' }}</td></tr>
                </tbody>
            </table></div>
            <div class="prop-totais">
                <div v-if="temMensal"><span>Mensalidade</span><strong>{{ reais(it.mensalidade) }}</strong></div>
                <div v-if="temMensal && temUnico"><span>{{ rotuloUnico }}</span><strong>{{ reais(it.instalacao) }}</strong></div>
                <div v-if="temMensal"><span>Prazo</span><strong>{{ it.prazoMeses }} meses</strong></div>
                <div class="prop-total"><span>{{ temMensal ? 'Valor total do contrato' : 'Valor total' }}</span><strong>{{ reais(it.valorTotal) }}</strong></div>
            </div>
        </template>
        <p v-else class="suave">Esta oportunidade ainda não tem itens. Volte e adicione os produtos da proposta.</p>
        <footer class="prop-rodape">{{ p.observacao }}</footer>
    </article>
</template>
