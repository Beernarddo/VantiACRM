<!-- Cadastrar/editar cliente (o antigo formOrganizacao). Abra com `formOrganizacao(org?)` de util/formularios.js.
     Devolve o cliente salvo, ou null se cancelou. -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { camposDe } from '../util/dados.js';
import { SITUACAO, cnpjFmt, numOuNull } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CampoResponsavel from './CampoResponsavel.vue';
import CamposPersonalizados from './CamposPersonalizados.vue';

const props = defineProps({ org: { type: Object, default: null } });
const { fechar } = useModal();
const { org } = props;

const defs = await camposDe('CLIENTE');

const f = reactive({
    nome: org?.nome || '',
    nomeFantasia: org?.nomeFantasia || '',
    documento: cnpjFmt(org?.documento),
    situacao: org?.situacao || 'PROSPECT',
    segmento: org?.segmento || '',
    telefone: org?.telefone || '',
    email: org?.email || '',
    endereco: org?.endereco || '',
    cidade: org?.cidade || '',
    uf: org?.uf || '',
    site: org?.site || '',
    observacoes: org?.observacoes || '',
});
const responsavelId = ref(org?.responsavel?.id ?? null);
const extras = ref();

async function salvar() {
    const corpo = { ...f, responsavelId: numOuNull(responsavelId.value), extras: extras.value };
    const salvo = org ? await api.put('/api/organizacoes/' + org.id, corpo) : await api.post('/api/organizacoes', corpo);
    aviso('Cliente salvo.');
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>{{ org ? 'Editar cliente' : 'Cadastrar cliente' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="o-nome">Razão social</label><input id="o-nome" v-model="f.nome" name="nome" maxlength="160" required></div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="o-fant">Nome fantasia</label><input id="o-fant" v-model="f.nomeFantasia" name="nomeFantasia" maxlength="160"></div>
                <div class="campo"><label for="o-doc">CNPJ</label><input id="o-doc" v-model="f.documento" name="documento" maxlength="20" inputmode="numeric"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="o-sit">Situação</label>
                    <select id="o-sit" v-model="f.situacao" name="situacao"><option v-for="(n, k) in SITUACAO" :key="k" :value="k">{{ n }}</option></select></div>
                <div class="campo"><label for="o-seg">Segmento</label><input id="o-seg" v-model="f.segmento" name="segmento" maxlength="80" list="o-segs">
                    <datalist id="o-segs"><option>Comércio</option><option>Indústria</option><option>Serviços</option><option>Saúde</option><option>Educação</option><option>Varejo</option><option>Setor público</option></datalist></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="o-tel">Telefone</label><input id="o-tel" v-model="f.telefone" name="telefone" type="tel" maxlength="30"></div>
                <div class="campo"><label for="o-email">E-mail</label><input id="o-email" v-model="f.email" name="email" type="email" maxlength="160"></div>
            </div>
            <div class="campo"><label for="o-end">Endereço</label><input id="o-end" v-model="f.endereco" name="endereco" maxlength="300"></div>
            <div class="grade-3 compacta" style="grid-template-columns: minmax(0,3fr) minmax(0,1fr) minmax(0,3fr)">
                <div class="campo"><label for="o-cidade">Cidade</label><input id="o-cidade" v-model="f.cidade" name="cidade" maxlength="80"></div>
                <div class="campo"><label for="o-uf">UF</label><input id="o-uf" v-model="f.uf" name="uf" maxlength="2" style="text-transform:uppercase"></div>
                <div class="campo"><label for="o-site">Site</label><input id="o-site" v-model="f.site" name="site" maxlength="160"></div>
            </div>
            <CamposPersonalizados v-model="extras" :defs="defs" :valores="org?.extras" />
            <CampoResponsavel v-model="responsavelId" />
            <div class="campo"><label for="o-obs">Observações</label><textarea id="o-obs" v-model="f.observacoes" name="observacoes" maxlength="2000" rows="3"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
