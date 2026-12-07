<!-- Nova conta de cliente (o antigo novaConta()): empresa, modelo de negócio, plano, teste grátis e o administrador.
     Abrir com abrirModal(FormNovaConta, { planos }). Devolve { empresa, nome, email, senhaProvisoria } ou null. -->
<script setup>
import { reactive } from 'vue';
import { get, post } from '../api.js';
import { reais } from '../estado.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

const props = defineProps({ planos: { type: Array, default: () => [] } });
const { fechar } = useModal();

const segmentos = await get('/segmentos');
const ativos = props.planos.filter(p => p.ativo);
const f = reactive({ empresa: '', segmento: segmentos[0]?.codigo ?? '', planoId: ativos[0]?.id ?? '', testeDias: '14', nome: '', email: '' });

async function criar() {
    const c = await post('/contas', { ...f, planoId: Number(f.planoId), testeDias: Number(f.testeDias) });
    fechar({ empresa: f.empresa, nome: f.nome, email: c.email, senhaProvisoria: c.senhaProvisoria });
}
</script>

<template>
    <Modal>
        <h2>Nova conta de cliente</h2>
        <p class="suave pequeno">A conta nasce no modelo e no plano escolhidos. Depois use "Configurar" para deixar tudo pronto antes de entregar.</p>
        <Formulario :acao="criar" v-slot="{ enviando }">
            <div class="campo"><label for="n-emp">Empresa do cliente</label><input id="n-emp" v-model="f.empresa" name="empresa" maxlength="160" required></div>
            <div class="grade-2 compacta">
                <div class="campo">
                    <label for="n-seg">Tipo de negócio</label>
                    <select id="n-seg" v-model="f.segmento" name="segmento">
                        <option v-for="s in segmentos" :key="s.codigo" :value="s.codigo">{{ s.nome }}</option>
                    </select>
                </div>
                <div class="campo">
                    <label for="n-plano">Plano</label>
                    <select id="n-plano" v-model="f.planoId" name="planoId">
                        <option v-for="p in ativos" :key="p.id" :value="p.id">{{ p.nome }}{{ p.precoMensal != null ? ' · ' + reais(p.precoMensal) : '' }}</option>
                    </select>
                </div>
            </div>
            <div class="campo">
                <label for="n-teste">Começa como</label>
                <select id="n-teste" v-model="f.testeDias" name="testeDias">
                    <option value="14">Teste grátis de 14 dias</option><option value="7">Teste grátis de 7 dias</option>
                    <option value="30">Teste grátis de 30 dias</option><option value="0">Cliente pagante (sem teste)</option>
                </select>
                <div class="dica">No teste o cliente usa o plano inteiro. 3 dias antes do fim o administrador recebe um e-mail; na data a conta é suspensa até você converter ou estender.</div>
            </div>
            <div class="grade-2 compacta">
                <div class="campo"><label for="n-nome">Nome do administrador</label><input id="n-nome" v-model="f.nome" name="nome" maxlength="120" required></div>
                <div class="campo"><label for="n-email">E-mail do administrador</label><input id="n-email" v-model="f.email" name="email" type="email" maxlength="160" required></div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Criar conta</button>
            </div>
        </Formulario>
    </Modal>
</template>
