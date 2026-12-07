<!-- Modal "Nova busca" / "Editar busca" de uma conexão: de qual endereço trazer, onde está a lista e qual campo
     de lá vira qual campo do Vantia. "Ler exemplo" chama o sistema e oferece os campos encontrados.
     abrirModal(FormBusca, { conexao, busca, destinos }) -> busca salva | null -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({
    conexao: { type: Object, required: true },
    busca: { type: Object, default: null },
    /** GET /api/conexoes/campos: { LEADS: { nome, campos: [{ campo, nome }] }, OPORTUNIDADES: {...}, CONTATOS: {...}, CONTRATOS: {...} } */
    destinos: { type: Object, required: true },
});
const { fechar } = useModal();
const b = props.busca;

const f = reactive({
    destino: b?.destino || 'LEADS', caminho: b?.caminho || '', listaEm: b?.listaEm || '', automatica: !!b?.automatica,
    criarEtapas: !!b?.criarEtapas,
    mapa: { ...(b?.mapa || {}) },
});
const campos = computed(() => props.destinos[f.destino].campos);

// ---------- ler um exemplo no sistema do cliente ----------
const lendo = ref(false);
const leitura = ref(null); // { ok, mensagem | erro, campos, exemplo }
const origem = computed(() => leitura.value?.campos || []);

async function lerExemplo() {
    if (!f.caminho.trim()) { aviso('Informe o endereço da lista primeiro.', 'erro'); return; }
    lendo.value = true;
    try {
        const r = await api.post(`/api/conexoes/${props.conexao.id}/testar`, { caminho: f.caminho, listaEm: f.listaEm });
        leitura.value = r;
        if (r.ok && r.campos?.length) sugerir(r.campos);
    } catch (e) { leitura.value = { ok: false, erro: e.message }; }
    finally { lendo.value = false; }
}

// Liga sozinho os campos de nome parecido (só os que ainda estão vazios).
const APELIDOS = {
    codigoExterno: ['id', 'codigo', 'code'], razaoSocial: ['razaosocial', 'empresa', 'nomeempresa', 'cliente', 'nome', 'company'],
    cnpj: ['cnpj', 'documento'], contatoNome: ['contatonome', 'contato', 'nomecontato'], contato: ['contato', 'contatonome'],
    telefone: ['telefone', 'celular', 'fone', 'phone'], email: ['email'], status: ['status', 'situacao'], etapa: ['etapa', 'fase', 'stage'],
    dataFechamento: ['datafechamento', 'fechadaem', 'fechadoem', 'closedat'],
    origem: ['origem', 'source'], titulo: ['titulo', 'nome', 'title'], empresa: ['empresa', 'razaosocial', 'cliente'],
    valor: ['valor', 'valortotal', 'total'], mensalidade: ['mensalidade', 'valormensal'], observacoes: ['observacoes', 'observacao', 'obs'],
    interesse: ['interesse', 'produto'], produto: ['produto'], campanha: ['campanha'],
    // Contatos (pessoas dos clientes).
    nome: ['nome', 'nomecontato', 'contatonome', 'contato', 'pessoa', 'name'], celular: ['celular', 'whatsapp', 'mobile', 'cel'],
    ramal: ['ramal', 'extensao'], cargo: ['cargo', 'funcao'], departamento: ['departamento', 'setor', 'area', 'rotulo'],
    papeis: ['papeis', 'papel', 'tipos', 'tipo'], papelLegal: ['papellegal', 'legal'], papelCobranca: ['papelcobranca', 'cobranca'],
    papelAutorizacao: ['papelautorizacao', 'autorizacao'], papelInstalacao: ['papelinstalacao', 'instalacao'],
    // Contratos.
    numero: ['numero', 'numerocontrato', 'contrato'], valorMensal: ['valormensal', 'mensalidade', 'valor'],
    valorInstalacao: ['valorinstalacao', 'instalacao', 'taxainstalacao'], quantidade: ['quantidade', 'qtd', 'qtde'],
    dataInicio: ['datainicio', 'inicio', 'ativacao', 'dataativacao'], prazoMeses: ['prazomeses', 'prazo', 'meses', 'vigencia'],
    renovacaoAutomatica: ['renovacaoautomatica', 'renovaautomatico', 'renovacao'],
    dataFim: ['datafim', 'fim', 'encerramento', 'dataencerramento', 'datacancelamento'],
};
const chave = s => s.toLowerCase().normalize('NFD').replace(/[^a-z0-9]/g, '');
function sugerir(encontrados) {
    // Primeiro os de nome igual; os apelidos não pegam um campo de lá que já tem dono de nome igual
    // (com "telefone" e "celular" dos dois lados, o celular de lá não vai parar também no telefone).
    const comDono = new Set();
    for (const c of campos.value) {
        const igual = encontrados.find(e => chave(e) === chave(c.campo));
        if (!igual) continue;
        comDono.add(igual);
        if (!f.mapa[c.campo]) f.mapa[c.campo] = igual;
    }
    for (const c of campos.value) {
        if (f.mapa[c.campo]) continue;
        const achado = (APELIDOS[c.campo] || []).map(n => encontrados.find(e => chave(e) === n && !comDono.has(e))).find(Boolean);
        if (achado) f.mapa[c.campo] = achado;
    }
}

function trocarDestino() { f.mapa = {}; if (origem.value.length) sugerir(origem.value); }

async function salvar() {
    const mapa = Object.fromEntries(campos.value.map(c => [c.campo, (f.mapa[c.campo] || '').trim()]).filter(([, v]) => v));
    const corpo = { destino: f.destino, caminho: f.caminho, listaEm: f.listaEm, mapa, automatica: f.automatica,
        criarEtapas: f.destino === 'OPORTUNIDADES' && f.criarEtapas };
    const salva = b ? await api.put('/api/conexoes/buscas/' + b.id, corpo) : await api.post(`/api/conexoes/${props.conexao.id}/buscas`, corpo);
    aviso('Busca salva.');
    fechar(salva);
}
</script>

<template>
    <Modal largo>
        <h2>{{ b ? 'Editar busca' : 'Nova busca' }} <span class="suave pequeno">em {{ conexao.nome }}</span></h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="bs-dest">O que trazer</label>
                    <select id="bs-dest" v-model="f.destino" name="destino" @change="trocarDestino">
                        <option v-for="(d, k) in destinos" :key="k" :value="k">{{ d.nome }}</option>
                    </select></div>
                <div class="campo"><label for="bs-lista">Campo da resposta com a lista</label><input id="bs-lista" v-model="f.listaEm" name="listaEm" maxlength="120" placeholder="vazio = a resposta já é a lista">
                    <div class="dica">Ex.: <code>content</code> ou <code>data.itens</code>.</div></div>
            </div>
            <div class="campo"><label for="bs-cam">Endereço que devolve a lista</label>
                <div class="bs-linha">
                    <input id="bs-cam" v-model="f.caminho" name="caminho" maxlength="500" required placeholder="/api/leads">
                    <button class="botao secundario" type="button" :disabled="lendo" @click="lerExemplo">{{ lendo ? 'Lendo…' : 'Ler exemplo' }}</button>
                </div>
                <div class="dica">Continuação do endereço da conexão ({{ conexao.urlBase }}). Pode ter filtros, ex.: <code>/api/leads?size=500</code>.</div>
                <div v-if="leitura" class="pequeno" :class="leitura.ok ? 'bs-ok' : 'bs-falha'" role="status">{{ leitura.ok ? leitura.mensagem : leitura.erro }}</div>
            </div>

            <div class="campo"><span class="rotulo">Ligue os campos</span>
                <p class="suave pequeno" style="margin:0 0 8px">Para cada campo do Vantia, diga qual campo do outro sistema traz o valor. Deixe em branco o que não existir lá.
                    <template v-if="!origem.length">Clique em "Ler exemplo" para escolher numa lista em vez de digitar.</template></p>
                <div class="bs-mapa">
                    <template v-for="c in campos" :key="c.campo">
                        <label :for="'bs-m-' + c.campo">{{ c.nome }}</label>
                        <input :id="'bs-m-' + c.campo" v-model="f.mapa[c.campo]" maxlength="120" :list="origem.length ? 'bs-origem' : null" placeholder="campo do outro sistema">
                    </template>
                </div>
                <datalist id="bs-origem"><option v-for="o in origem" :key="o">{{ o }}</option></datalist>
                <div class="dica">O "código no outro sistema" é o que evita duplicar: com ele, buscar de novo atualiza em vez de criar outro.</div>
            </div>

            <details v-if="leitura?.exemplo" class="bs-exemplo">
                <summary>Ver o primeiro registro que veio</summary>
                <pre class="codigo">{{ JSON.stringify(leitura.exemplo, null, 2) }}</pre>
            </details>

            <label v-if="f.destino === 'OPORTUNIDADES'" class="linha-check" style="margin-bottom:8px"><input v-model="f.criarEtapas" type="checkbox" name="criarEtapas"> Criar no funil as etapas que não existirem</label>
            <label class="linha-check" style="margin-bottom:12px"><input v-model="f.automatica" type="checkbox" name="automatica"> Buscar sozinho de hora em hora</label>

            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>

<style scoped>
.bs-linha { display: flex; gap: 8px; }
.bs-linha input { flex: 1; min-width: 0; }
.bs-mapa { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 6px 12px; align-items: center; max-height: 300px; overflow: auto; padding-right: 4px; }
.bs-mapa label { font-size: 13px; }
.bs-ok { color: var(--ok-texto); margin-top: 6px; }
.bs-falha { color: var(--erro-texto); margin-top: 6px; }
.bs-exemplo { margin: 0 0 12px; }
.bs-exemplo summary { cursor: pointer; color: var(--texto-suave); font-size: 13px; }
.bs-exemplo pre { max-height: 200px; overflow: auto; }
</style>
