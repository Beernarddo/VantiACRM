<!-- Modal "Metas de <mês>": meta em R$ e nº de vendas de cada pessoa (o antigo `definir` de telas/metas.js).
     abrirModal(FormMetas, { metas: respostaDeApiMetas }) -> true se salvou | false -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { lerValor, numOuNull, valorParaInput } from '@/util/formato.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import { nomeMes } from './metas.js';

const props = defineProps({ metas: { type: Object, required: true } });
const { fechar } = useModal();

const r = props.metas;
const linhas = [...r.linhas].sort((a, b) => a.usuario.nome.localeCompare(b.usuario.nome));
// Uma entrada por pessoa: { v: meta em reais (texto), q: nº de vendas }.
const f = reactive(Object.fromEntries(linhas.map(l => [l.usuario.id, { v: valorParaInput(l.metaValor), q: l.metaQuantidade ?? '' }])));

async function salvar() {
    await api.put('/api/metas/' + r.mes, linhas.map(l => ({
        usuarioId: l.usuario.id,
        metaValor: lerValor(f[l.usuario.id].v),
        metaQuantidade: numOuNull(f[l.usuario.id].q),
    })));
    aviso('Metas salvas.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>Metas de {{ nomeMes(r.mes) }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="tabela-rolagem"><table>
                <thead><tr><th>Pessoa</th><th>Meta em R$</th><th>Nº de vendas</th></tr></thead>
                <tbody>
                    <tr v-for="l in linhas" :key="l.usuario.id">
                        <td>{{ l.usuario.nome }}</td>
                        <td><input v-model="f[l.usuario.id].v" :name="'v' + l.usuario.id" inputmode="decimal" :aria-label="'Meta em reais de ' + l.usuario.nome" style="width:130px"></td>
                        <td><input v-model="f[l.usuario.id].q" :name="'q' + l.usuario.id" type="number" min="0" :aria-label="'Meta de vendas de ' + l.usuario.nome" style="width:90px"></td>
                    </tr>
                </tbody>
            </table></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar metas</button>
            </div>
        </Formulario>
    </Modal>
</template>
