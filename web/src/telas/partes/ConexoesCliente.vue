<!-- Integrações > Conectar o seu sistema: o Vantia entra na API do sistema do cliente (outro CRM, ERP) e busca
     leads e oportunidades. Cada conexão tem as suas buscas (endereço + mapa de campos). -->
<script setup>
import { ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { dataHora } from '@/util/formato.js';
import { abrirModal, confirmar } from '@/util/modais.js';
import FormConexao from './FormConexao.vue';
import FormBusca from './FormBusca.vue';

const conexoes = ref([]);
const destinos = ref({});
const erro = ref('');
/** Resultado do último "Testar" (por conexão) e do último "Buscar agora" (por busca). */
const testes = ref({});
const resultados = ref({});
const ocupado = ref(null);

async function recarregar() {
    try {
        [conexoes.value, destinos.value] = await Promise.all([api.get('/api/conexoes'), api.get('/api/conexoes/campos')]);
        erro.value = '';
    } catch (e) { erro.value = e.message; }
}
await recarregar();

const ACESSO = { NENHUMA: 'sem autenticação', CABECALHO: 'chave de API', LOGIN: 'usuário e senha' };

async function nova() {
    const c = await abrirModal(FormConexao);
    if (!c) return;
    await recarregar();
    testar(c);
}
async function editar(c) { if (await abrirModal(FormConexao, { conexao: c })) recarregar(); }
async function testar(c) {
    ocupado.value = 'c' + c.id;
    try {
        const r = await api.post(`/api/conexoes/${c.id}/testar`);
        const texto = r.ok ? 'Conectou. ' + r.mensagem : 'Não conectou: ' + r.erro;
        testes.value = { ...testes.value, [c.id]: { ok: r.ok, texto } };
        aviso(texto, r.ok ? 'ok' : 'erro');
    } catch (e) { aviso(e.message, 'erro'); }
    finally { ocupado.value = null; }
}
async function ligarDesligar(c) {
    try {
        await api.put('/api/conexoes/' + c.id, { nome: c.nome, urlBase: c.urlBase, autenticacao: c.autenticacao, cabecalho: c.cabecalho,
            loginCaminho: c.loginCaminho, loginCampo: c.loginCampo, ativo: !c.ativo });
        aviso(c.ativo ? 'Conexão desligada: as buscas param até ligar de novo.' : 'Conexão ligada.');
        recarregar();
    } catch (e) { aviso(e.message, 'erro'); }
}
async function excluir(c) {
    if (!await confirmar('Excluir conexão', `"${c.nome}" e as buscas dela são apagadas. O que já foi trazido para o Vantia continua.`, 'Excluir', true)) return;
    try { await api.del('/api/conexoes/' + c.id); aviso('Conexão excluída.'); recarregar(); }
    catch (e) { aviso(e.message, 'erro'); }
}

async function novaBusca(c) { if (await abrirModal(FormBusca, { conexao: c, destinos: destinos.value })) recarregar(); }
async function editarBusca(c, b) { if (await abrirModal(FormBusca, { conexao: c, busca: b, destinos: destinos.value })) recarregar(); }
async function rodar(b) {
    ocupado.value = 'b' + b.id;
    try {
        const r = await api.post(`/api/conexoes/buscas/${b.id}/rodar`);
        resultados.value = { ...resultados.value, [b.id]: r };
        aviso(r.ok ? r.mensagem : 'A busca falhou: ' + r.erro, r.ok ? 'ok' : 'erro');
        recarregar();
    } catch (e) { aviso(e.message, 'erro'); }
    finally { ocupado.value = null; }
}
async function excluirBusca(b) {
    if (!await confirmar('Excluir busca', 'O Vantia para de trazer esses dados. O que já veio continua.', 'Excluir', true)) return;
    try { await api.del('/api/conexoes/buscas/' + b.id); recarregar(); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <section class="cartao" data-conexoes>
        <div class="cabecalho" style="margin-bottom:8px">
            <h2 style="margin:0">Conectar o seu sistema</h2>
            <button v-if="!erro" class="botao" type="button" @click="nova">Nova conexão</button>
        </div>
        <p class="suave pequeno">Se a sua empresa já usa outro sistema (um CRM, um ERP) e ele tem API, cadastre aqui o endereço e o acesso:
            o Vantia entra nele e <strong>busca</strong> os leads, as oportunidades, os contatos dos clientes e os contratos. Você diz qual campo de lá vira qual campo daqui.
            O Vantia só lê: não altera nada no outro sistema.</p>
        <p v-if="erro" class="suave">Não foi possível carregar as conexões: {{ erro }}</p>
        <p v-else-if="!conexoes.length" class="suave">Nenhuma conexão ainda. Crie uma para trazer os dados do sistema que você já usa.</p>

        <article v-for="c in conexoes" :key="c.id" class="cx" :data-conexao="c.id">
            <div class="cx-topo">
                <div>
                    <strong>{{ c.nome }}</strong>
                    <span v-if="c.ativo" class="selo verde">Ativa</span><span v-else class="selo cinza">Desligada</span>
                    <div class="suave pequeno cx-url">{{ c.urlBase }} · {{ ACESSO[c.autenticacao] }}</div>
                    <div v-if="testes[c.id]" class="pequeno" :class="testes[c.id].ok ? 'cx-ok' : 'cx-falha'" role="status">{{ testes[c.id].texto }}</div>
                </div>
                <div class="cx-acoes">
                    <button class="botao secundario mini" type="button" :disabled="ocupado === 'c' + c.id" @click="testar(c)">Testar</button>
                    <button class="botao secundario mini" type="button" @click="editar(c)">Editar</button>
                    <button class="botao secundario mini" type="button" @click="ligarDesligar(c)">{{ c.ativo ? 'Desligar' : 'Ligar' }}</button>
                    <button class="botao perigo mini" type="button" @click="excluir(c)">Excluir</button>
                </div>
            </div>

            <div v-if="c.buscas.length" class="tabela-rolagem"><table>
                <thead><tr><th>Traz</th><th>De onde</th><th class="opcional">Última busca</th><th></th></tr></thead>
                <tbody>
                    <tr v-for="b in c.buscas" :key="b.id" :data-busca="b.id">
                        <td><strong>{{ destinos[b.destino]?.nome || b.destino }}</strong>
                            <div class="suave pequeno">{{ Object.keys(b.mapa).length }} campo(s) ligado(s){{ b.automatica ? ' · de hora em hora' : '' }}</div></td>
                        <td><code class="cx-url">{{ b.caminho }}</code></td>
                        <td class="opcional"><template v-if="b.ultimaEm">{{ dataHora(b.ultimaEm) }}
                                <div class="pequeno" :class="b.ultimoOk ? 'suave' : 'cx-falha'">{{ b.ultimoResultado }}</div></template>
                            <span v-else class="suave">nunca</span></td>
                        <td><div class="cx-acoes">
                            <button class="botao mini" type="button" :disabled="ocupado === 'b' + b.id || !c.ativo" @click="rodar(b)">{{ ocupado === 'b' + b.id ? 'Buscando…' : 'Buscar agora' }}</button>
                            <button class="botao secundario mini" type="button" @click="editarBusca(c, b)">Editar</button>
                            <button class="botao perigo mini" type="button" @click="excluirBusca(b)">Excluir</button>
                        </div>
                        <ul v-if="resultados[b.id]?.primeirosErros?.length" class="cx-erros pequeno">
                            <li v-for="e in resultados[b.id].primeirosErros" :key="e.linha">Registro {{ e.linha }}{{ e.codigoExterno ? ' (' + e.codigoExterno + ')' : '' }}: {{ e.erro }}</li>
                        </ul></td>
                    </tr>
                </tbody>
            </table></div>
            <p v-else class="suave pequeno" style="margin:8px 0">Conexão pronta. Falta dizer o que trazer dela.</p>
            <button class="botao secundario mini" type="button" @click="novaBusca(c)">+ Nova busca</button>
        </article>
    </section>
</template>

<style scoped>
.cx { border-top: 1px solid var(--linha); padding: 14px 0 6px; }
.cx-topo { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; margin-bottom: 8px; }
.cx-topo .selo { margin-left: 8px; }
.cx-url { overflow-wrap: anywhere; }
.cx-acoes { display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; }
.cx-ok { color: var(--ok-texto); }
.cx-falha { color: var(--erro-texto); }
.cx-erros { margin: 8px 0 0; padding-left: 18px; color: var(--erro-texto); text-align: left; }
</style>
