<!-- Configurações > Integrações: chaves de API, webhooks (o Vantia avisa outro sistema), tempo real (WebSocket)
     e instruções para conectar outro CRM. (de telas/integracoes.js; webhooks e tempo real são novos) -->
<script setup>
import { onUnmounted, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aoEvento } from '@/tempo-real.js';
import { aviso } from '@/util/aviso.js';
import { dataHora, LAYOUT_INTEGRACAO } from '@/util/formato.js';
import { mostrarLayout } from '@/util/formularios.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import ConexoesCliente from './ConexoesCliente.vue';
import FormChaveApi from './FormChaveApi.vue';
import FormWebhook from './FormWebhook.vue';
import EntregasWebhook from './EntregasWebhook.vue';
import SegredoGerado from './SegredoGerado.vue';

defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();

// ---------- tempo real: os últimos eventos que chegaram nesta aba ----------
const recebidos = ref([]);
let proximo = 0;
const parar = aoEvento('*', ev => {
    recebidos.value = [{ chave: ++proximo, evento: ev.evento, hora: new Date().toLocaleTimeString('pt-BR') }, ...recebidos.value].slice(0, 10);
});
onUnmounted(parar);

const enderecoWs = (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
const exemploEntrar = '{"tipo":"entrar","token":"<chave vtk_...>","eventos":["lead.*"]}';

// ---------- chaves de API ----------
const chaves = ref(await api.get('/api/chaves'));
async function recarregarChaves() {
    try { chaves.value = await api.get('/api/chaves'); } catch (e) { aviso(e.message, 'erro'); }
}
async function gerarChave() {
    const r = await abrirModal(FormChaveApi);
    if (!r) return;
    await abrirModal(SegredoGerado, { titulo: 'Chave gerada', segredo: r.segredo, nome: 'chave' });
    recarregarChaves();
}
async function revogar(c) {
    if (!await confirmar('Revogar chave', `A chave "${c.nome}" para de funcionar na hora. O sistema que a usa não conseguirá mais enviar dados.`, 'Revogar', true)) return;
    try { await api.del('/api/chaves/' + c.id); aviso('Chave revogada.'); recarregarChaves(); }
    catch (e) { aviso(e.message, 'erro'); }
}

// ---------- webhooks ----------
const webhooks = ref([]);
const catalogo = ref([]);
/** Mensagem quando a lista de webhooks não pôde ser lida (ex.: sem permissão): o resto da tela continua valendo. */
const erroWebhooks = ref('');
/** Resultado do último "Testar" de cada webhook: { [id]: { ok, texto } }. */
const testes = ref({});
const testando = ref(null);

async function recarregarWebhooks() {
    try {
        [webhooks.value, catalogo.value] = await Promise.all([api.get('/api/webhooks'), api.get('/api/webhooks/catalogo')]);
        erroWebhooks.value = '';
    } catch (e) { erroWebhooks.value = e.message; }
}
await recarregarWebhooks();

const nomeEvento = e => (e === '*' ? 'Todos os eventos' : e);

async function novoWebhook() {
    const r = await abrirModal(FormWebhook, { catalogo: catalogo.value });
    if (!r) return;
    await abrirModal(SegredoGerado, { titulo: 'Webhook criado', segredo: r.segredo, nome: 'segredo' });
    recarregarWebhooks();
}
async function editarWebhook(w) {
    if (await abrirModal(FormWebhook, { webhook: w, catalogo: catalogo.value })) recarregarWebhooks();
}
async function ligarDesligar(w) {
    try {
        await api.put('/api/webhooks/' + w.id, { ativo: !w.ativo });
        aviso(w.ativo ? 'Webhook desligado: ele não recebe mais avisos até ligar de novo.' : 'Webhook ligado.');
        recarregarWebhooks();
    } catch (e) { aviso(e.message, 'erro'); }
}
async function testar(w) {
    testando.value = w.id;
    try {
        const r = await api.post(`/api/webhooks/${w.id}/testar`);
        const texto = r.ok ? `Teste entregue (resposta ${r.status}).`
            : 'O teste falhou: ' + (r.erro || (r.status ? 'o endereço respondeu ' + r.status : 'sem resposta')) + '.';
        testes.value = { ...testes.value, [w.id]: { ok: r.ok, texto } };
        aviso(texto, r.ok ? 'ok' : 'erro');
    } catch (e) { aviso(e.message, 'erro'); }
    finally { testando.value = null; }
}
const verEntregas = w => abrirModal(EntregasWebhook, { webhook: w });
async function excluirWebhook(w) {
    if (!await confirmar('Excluir webhook', `"${w.nome}" deixa de receber os avisos na hora. O histórico de entregas dele também é apagado.`, 'Excluir', true)) return;
    try { await api.del('/api/webhooks/' + w.id); aviso('Webhook excluído.'); recarregarWebhooks(); }
    catch (e) { aviso(e.message, 'erro'); }
}

// ---------- como conectar outro CRM ----------
const base = location.origin + '/api/integracao/v1';
const exemploLead = JSON.stringify([{
    codigoExterno: 'ID-NO-OUTRO-CRM-123', razaoSocial: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90',
    contatoNome: 'Joana Lima', telefone: '(11) 99999-0000', interesse: 'Link dedicado', status: 'Novo',
    origem: 'Site', responsavel: sessao.usuario.email,
}], null, 2);
const exemploOp = JSON.stringify([{
    codigoExterno: 'OP-123', empresa: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90', produto: 'Link dedicado',
    tipo: 'Nova venda', etapa: 'Proposta', status: 'Aberta', mensalidade: 1200, instalacao: 500, valor: 14900,
    previsaoFechamento: '2026-12-31',
}], null, 2);
const exemploContato = JSON.stringify([{
    codigoExterno: 'CT-123', nome: 'Joana Lima', empresa: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90',
    email: 'joana@padariacentral.com.br', telefone: '(11) 3333-0000', ramal: '21', celular: '(11) 99999-0000',
    cargo: 'Gerente financeira', departamento: 'Financeiro', papeis: ['Cobrança', 'Autorização'],
}], null, 2);
const exemploContrato = JSON.stringify([{
    codigoExterno: 'CTR-123', empresa: 'Padaria Central LTDA', cnpj: '12.345.678/0001-90', numero: '2026/001',
    produto: 'Link dedicado', valorMensal: 1200, valorInstalacao: 500, dataInicio: '2026-01-15', prazoMeses: 24,
    renovacaoAutomatica: true, status: 'Ativo',
}], null, 2);
const curl = (qual, exemplo) => `curl -X POST ${base}/${qual} \\\n  -H "X-Api-Key: SUA_CHAVE" \\\n  -H "Content-Type: application/json" \\\n  -d '${exemplo}'`;
</script>

<template>
    <div class="grade-2" style="align-items:start">
        <section class="cartao">
            <div class="cabecalho" style="margin-bottom:8px">
                <h2 style="margin:0">Chaves de API</h2>
                <button class="botao" type="button" @click="gerarChave">Gerar chave</button>
            </div>
            <p class="suave pequeno">Cada sistema que vai mandar dados (outro CRM, uma automação) usa uma chave. Ela só grava na sua empresa e pode ser revogada a qualquer momento.</p>
            <div v-if="chaves.length" class="tabela-rolagem"><table>
                <thead><tr><th>Nome</th><th>Chave</th><th class="opcional">Último uso</th><th>Situação</th><th></th></tr></thead>
                <tbody>
                    <tr v-for="c in chaves" :key="c.id">
                        <td><strong>{{ c.nome }}</strong><div class="suave pequeno">por {{ c.criadoPor.nome }} em {{ dataHora(c.criadoEm) }}</div></td>
                        <td><code>{{ c.prefixo }}…</code></td>
                        <td class="opcional"><template v-if="c.ultimoUso">{{ dataHora(c.ultimoUso) }}</template><span v-else class="suave">nunca</span></td>
                        <td><span v-if="c.revogada" class="selo cinza">Revogada</span><span v-else class="selo verde">Ativa</span></td>
                        <td><button v-if="!c.revogada" class="botao perigo mini" type="button" @click="revogar(c)">Revogar</button></td>
                    </tr>
                </tbody>
            </table></div>
            <p v-else class="suave">Nenhuma chave ainda. Gere uma quando for conectar outro sistema.</p>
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

    <ConexoesCliente />

    <section class="cartao">
        <div class="cabecalho" style="margin-bottom:8px">
            <h2 style="margin:0">Webhooks</h2>
            <button v-if="!erroWebhooks" class="botao" type="button" @click="novoWebhook">Novo webhook</button>
        </div>
        <p class="suave pequeno">Com um webhook, o Vantia avisa outro sistema assim que algo acontece (um lead criado, uma venda ganha...).
            Ele faz um <code>POST</code> no endereço que você cadastrar, com o evento em JSON e os cabeçalhos <code>X-Vantia-Evento</code> (o nome do evento),
            <code>X-Vantia-Entrega</code> (o número da entrega, igual em todas as tentativas) e <code>X-Vantia-Assinatura</code>
            (<code>sha256=</code> seguido do HMAC do corpo, calculado com o segredo do webhook). Se o seu sistema responder com sucesso (2xx) em até 10 segundos,
            a entrega está feita; senão, o Vantia tenta de novo depois de 1, 5 e 30 minutos, 2 horas e 6 horas.</p>
        <p v-if="erroWebhooks" class="suave">Não foi possível carregar os webhooks: {{ erroWebhooks }}</p>
        <div v-else-if="webhooks.length" class="tabela-rolagem"><table>
            <thead><tr><th>Nome</th><th>Eventos</th><th class="opcional">Último envio</th><th>Situação</th><th></th></tr></thead>
            <tbody>
                <tr v-for="w in webhooks" :key="w.id">
                    <td><strong>{{ w.nome }}</strong><div class="suave pequeno wh-url">{{ w.url }}</div></td>
                    <td><div class="wh-selos"><span v-for="e in w.eventos" :key="e" class="selo">{{ nomeEvento(e) }}</span></div></td>
                    <td class="opcional"><template v-if="w.ultimoEnvio">{{ dataHora(w.ultimoEnvio) }}<div v-if="w.ultimoStatus" class="suave pequeno">resposta {{ w.ultimoStatus }}</div></template>
                        <span v-else class="suave">nunca</span></td>
                    <td><span v-if="w.ativo" class="selo verde">Ativo</span>
                        <template v-else><span class="selo cinza">Desligado</span><div v-if="w.desligadoMotivo" class="suave pequeno">{{ w.desligadoMotivo }}</div></template>
                        <div v-if="w.ativo && w.falhasSeguidas" class="suave pequeno">{{ w.falhasSeguidas }} falha(s) seguida(s)</div>
                        <div v-if="testes[w.id]" class="pequeno" :class="testes[w.id].ok ? 'wh-ok' : 'wh-falha'">{{ testes[w.id].texto }}</div></td>
                    <td><div class="wh-acoes">
                        <button class="botao secundario mini" type="button" @click="editarWebhook(w)">Editar</button>
                        <button class="botao secundario mini" type="button" @click="ligarDesligar(w)">{{ w.ativo ? 'Desligar' : 'Ligar' }}</button>
                        <button class="botao secundario mini" type="button" :disabled="testando === w.id" @click="testar(w)">Testar</button>
                        <button class="botao secundario mini" type="button" @click="verEntregas(w)">Ver entregas</button>
                        <button class="botao perigo mini" type="button" @click="excluirWebhook(w)">Excluir</button>
                    </div></td>
                </tr>
            </tbody>
        </table></div>
        <p v-else class="suave">Nenhum webhook ainda. Crie um quando outro sistema precisar ser avisado do que acontece no Vantia.</p>
    </section>

    <section class="cartao">
        <h2>Tempo real (WebSocket)</h2>
        <p class="suave pequeno">Para receber os eventos na hora, sem esperar uma chamada, o seu sistema abre uma conexão com o endereço abaixo e,
            como primeira mensagem, se apresenta com uma chave de API e diz quais eventos quer (<code>lead.*</code> = tudo de leads; sem a lista = todos).
            A partir daí cada evento chega como uma mensagem em JSON. Os detalhes estão na documentação da API (<code>/api/docs</code>, que fica fechada: peça à Vantia para abrir durante a integração).</p>
        <div class="grade-2" style="align-items:start">
            <div>
                <h3>Endereço</h3>
                <pre class="codigo">{{ enderecoWs }}</pre>
                <h3 style="margin-top:12px">Primeira mensagem</h3>
                <pre class="codigo">{{ exemploEntrar }}</pre>
            </div>
            <div>
                <h3><span class="ao-vivo" aria-hidden="true"></span>Recebendo eventos agora</h3>
                <ul v-if="recebidos.length" class="ev-lista">
                    <li v-for="r in recebidos" :key="r.chave"><code>{{ r.evento }}</code><span class="suave pequeno">{{ r.hora }}</span></li>
                </ul>
                <p v-else class="suave pequeno">Nenhum evento chegou nesta aba ainda. Deixe esta tela aberta e, em outra aba, crie ou altere um lead, por exemplo:
                    ele aparece aqui na hora. São mostrados os 10 últimos.</p>
            </div>
        </div>
    </section>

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
                <tr><td><code>GET</code></td><td><code>{{ base }}/ping</code></td><td>Testar a chave (devolve o nome da empresa).</td></tr>
                <tr><td><code>POST</code></td><td><code>{{ base }}/leads</code></td><td>Criar/atualizar leads. <button class="link" type="button" @click="mostrarLayout('leads')">Campos ({{ LAYOUT_INTEGRACAO.leads.length }})</button></td></tr>
                <tr><td><code>POST</code></td><td><code>{{ base }}/oportunidades</code></td><td>Criar/atualizar oportunidades. <button class="link" type="button" @click="mostrarLayout('oportunidades')">Campos ({{ LAYOUT_INTEGRACAO.oportunidades.length }})</button></td></tr>
                <tr><td><code>POST</code></td><td><code>{{ base }}/contatos</code></td><td>Criar/atualizar as pessoas de contato dos clientes (telefones, setor, papéis). <button class="link" type="button" @click="mostrarLayout('contatos')">Campos ({{ LAYOUT_INTEGRACAO.contatos.length }})</button></td></tr>
                <tr><td><code>POST</code></td><td><code>{{ base }}/contratos</code></td><td>Criar/atualizar os contratos dos clientes. <button class="link" type="button" @click="mostrarLayout('contratos')">Campos ({{ LAYOUT_INTEGRACAO.contratos.length }})</button></td></tr>
            </tbody>
        </table></div>
        <div class="grade-2" style="margin-top:16px">
            <div><h3>Exemplo: leads</h3><pre class="codigo">{{ curl('leads', exemploLead) }}</pre></div>
            <div><h3>Exemplo: oportunidades</h3><pre class="codigo">{{ curl('oportunidades', exemploOp) }}</pre></div>
            <div><h3>Exemplo: contatos</h3><pre class="codigo">{{ curl('contatos', exemploContato) }}</pre></div>
            <div><h3>Exemplo: contratos</h3><pre class="codigo">{{ curl('contratos', exemploContrato) }}</pre></div>
        </div>
        <p class="suave pequeno">Empresa é achada pelo CNPJ (ou nome) e cadastrada se não existir. Etapa é o nome de uma etapa do funil. Responsável é o e-mail de um usuário (vazio = quem criou a chave). Números aceitam "1.200,50" ou 1200.5; datas, "31/12/2026" ou "2026-12-31".</p>
    </section>
</template>

<style scoped>
.wh-url { overflow-wrap: anywhere; }
.wh-selos, .wh-acoes { display: flex; flex-wrap: wrap; gap: 6px; }
.wh-acoes { justify-content: flex-end; }
.wh-ok { color: var(--ok-texto); }
.wh-falha { color: var(--erro-texto); }
.ev-lista { list-style: none; margin: 0; padding: 0; }
.ev-lista li { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 6px 0; border-bottom: 1px solid var(--linha); }
.ev-lista li:last-child { border-bottom: 0; }
.ao-vivo { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--verde); margin-right: 8px; vertical-align: middle; animation: ao-vivo 1.6s ease-in-out infinite; }
@keyframes ao-vivo { 50% { opacity: .3; } }
@media (prefers-reduced-motion: reduce) { .ao-vivo { animation: none; } }
</style>
