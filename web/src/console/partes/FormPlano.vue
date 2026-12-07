<!-- Novo plano ou edição de um (o antigo formPlano()): nome, preço, limite de usuários, descrição e módulos.
     Abrir com abrirModal(FormPlano, { plano }) (plano null = novo). Devolve true se salvou. -->
<script setup>
import { reactive, ref } from 'vue';
import { post, put } from '../api.js';
import { estado, numero, valorCampo } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const props = defineProps({ plano: { type: Object, default: null } });
const { fechar } = useModal();
const p = props.plano;

const f = reactive({
    nome: p?.nome || '', precoMensal: valorCampo(p?.precoMensal), maxUsuarios: p?.maxUsuarios ?? '',
    descricao: p?.descricao || '', ativo: !p || p.ativo,
});
const modulos = ref(p ? [...p.modulos] : []);

async function salvar() {
    const preco = numero(f.precoMensal);
    if (Number.isNaN(preco)) throw new Error('Preço inválido. Ex.: 299 ou 299,90');
    const corpo = {
        nome: f.nome, descricao: f.descricao, maxUsuarios: f.maxUsuarios ? Number(f.maxUsuarios) : null, precoMensal: preco,
        modulos: estado.modulos.filter(x => modulos.value.includes(x.chave)).map(x => x.chave), ativo: f.ativo,
    };
    if (p) await put('/planos/' + p.id, corpo); else await post('/planos', corpo);
    aviso('Plano salvo.');
    fechar(true);
}
</script>

<template>
    <Modal>
        <h2>{{ p ? 'Editar ' + p.nome : 'Novo plano' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="pl-nome">Nome</label><input id="pl-nome" v-model="f.nome" name="nome" maxlength="60" required></div>
                <div class="campo"><label for="pl-preco">Preço por mês (R$)</label><input id="pl-preco" v-model="f.precoMensal" name="precoMensal" inputmode="decimal" placeholder="sem preço"></div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="pl-max">Limite de usuários</label><input id="pl-max" v-model="f.maxUsuarios" name="maxUsuarios" inputmode="numeric" placeholder="ilimitado"></div>
            </div>
            <div class="campo"><label for="pl-desc">Descrição</label><input id="pl-desc" v-model="f.descricao" name="descricao" maxlength="300"></div>
            <div class="suave pequeno" style="margin-bottom:6px">Módulos incluídos:</div>
            <div class="caixas">
                <label v-for="x in estado.modulos" :key="x.chave" class="tipo" :title="x.descricao">
                    <input v-model="modulos" type="checkbox" :value="x.chave"><span>{{ x.nome }}</span>
                </label>
            </div>
            <label class="linha-check" style="margin-top:12px"><input v-model="f.ativo" type="checkbox" name="ativo"> Disponível para novas contas</label>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
