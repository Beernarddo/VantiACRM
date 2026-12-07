<!-- Novo/editar contato (o antigo formContato). Abra com `formContato(contato?, inicial?)` de util/formularios.js.
     Devolve o contato salvo, ou null se cancelou.

     Props: contato (para editar); inicial { organizacao? } (no formato { id, nome }, para já vir com o cliente). -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { camposDe } from '../util/dados.js';
import { numOuNull } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import CampoBusca from './CampoBusca.vue';
import CampoResponsavel from './CampoResponsavel.vue';
import CamposPersonalizados from './CamposPersonalizados.vue';

const props = defineProps({
    contato: { type: Object, default: null },
    inicial: { type: Object, default: () => ({}) },
});
const { fechar } = useModal();
const { contato, inicial } = props;

const defs = await camposDe('CONTATO');
const PAPEIS = [['papelLegal', 'Legal (assina)'], ['papelCobranca', 'Cobrança'], ['papelAutorizacao', 'Autorização'], ['papelInstalacao', 'Instalação']];

const f = reactive({
    nome: contato?.nome || '',
    cargo: contato?.cargo || '',
    departamento: contato?.departamento || '',
    celular: contato?.celular || '',
    telefone: contato?.telefone || '',
    ramal: contato?.ramal || '',
    email: contato?.email || '',
    papelLegal: !!contato?.papelLegal,
    papelCobranca: !!contato?.papelCobranca,
    papelAutorizacao: !!contato?.papelAutorizacao,
    papelInstalacao: !!contato?.papelInstalacao,
    observacoes: contato?.observacoes || '',
});
const empresa = ref(contato?.organizacao ?? inicial.organizacao ?? null);
const responsavelId = ref(contato?.responsavel?.id ?? null);
const extras = ref();

async function salvar() {
    const corpo = {
        ...f, organizacaoId: numOuNull(empresa.value?.id), responsavelId: numOuNull(responsavelId.value),
        extras: extras.value,
    };
    const salvo = contato ? await api.put('/api/contatos/' + contato.id, corpo) : await api.post('/api/contatos', corpo);
    aviso('Contato salvo.');
    fechar(salvo);
}
</script>

<template>
    <Modal>
        <h2>{{ contato ? 'Editar contato' : 'Novo contato' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="c-nome">Nome</label><input id="c-nome" v-model="f.nome" name="nome" maxlength="120" required></div>
            <CampoBusca v-model="empresa" nome="organizacaoId" tipo="organizacoes" rotulo="Cliente (empresa)" />
            <div class="grade-2 compacta">
                <div class="campo"><label for="c-cargo">Cargo</label><input id="c-cargo" v-model="f.cargo" name="cargo" maxlength="80"></div>
                <div class="campo"><label for="c-dep">Departamento</label><input id="c-dep" v-model="f.departamento" name="departamento" maxlength="80" list="c-deps">
                    <datalist id="c-deps"><option>Diretoria</option><option>Financeiro</option><option>Compras</option><option>TI</option><option>Comercial</option><option>Administrativo</option></datalist></div>
            </div>
            <div class="grade-3 compacta">
                <div class="campo"><label for="c-cel">Celular</label><input id="c-cel" v-model="f.celular" name="celular" type="tel" maxlength="30"></div>
                <div class="campo"><label for="c-tel">Telefone fixo</label><input id="c-tel" v-model="f.telefone" name="telefone" type="tel" maxlength="30"></div>
                <div class="campo"><label for="c-ramal">Ramal</label><input id="c-ramal" v-model="f.ramal" name="ramal" maxlength="10"></div>
            </div>
            <div class="campo"><label for="c-email">E-mail</label><input id="c-email" v-model="f.email" name="email" type="email" maxlength="160"></div>
            <div class="campo"><span class="rotulo">Papéis na empresa</span>
                <div class="tipos">
                    <label v-for="[k, n] in PAPEIS" :key="k" class="tipo"><input v-model="f[k]" type="checkbox" :name="k"><span>{{ n }}</span></label>
                </div></div>
            <CamposPersonalizados v-model="extras" :defs="defs" :valores="contato?.extras" />
            <CampoResponsavel v-model="responsavelId" />
            <div class="campo"><label for="c-obs">Observações</label><textarea id="c-obs" v-model="f.observacoes" name="observacoes" maxlength="2000" rows="3"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
