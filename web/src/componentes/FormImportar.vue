<!-- Importação de planilha CSV de leads ou oportunidades (o antigo formImportar).
     Abra com `formImportar('leads' | 'oportunidades')` de util/formularios.js.
     Devolve true se algo foi gravado (mesmo fechando por Esc ou clique fora), senão false. -->
<script setup>
import { ref } from 'vue';
import { api } from '../api.js';
import { aviso } from '../util/aviso.js';
import { abrirModal, useModal } from '../util/modais.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';
import MostrarLayout from './MostrarLayout.vue';

const props = defineProps({ qual: { type: String, required: true } });
const { fechar } = useModal();

const nome = props.qual === 'leads' ? 'leads' : 'oportunidades';
const arquivo = ref(null);
const r = ref(null);          // resultado da última importação
const gravou = ref(false);   // algo já foi gravado nesta janela?

function baixarModelo(formato = 'xlsx') {
    api.baixar(`/api/importacao/modelo/${nome}${formato === 'xlsx' ? '?formato=xlsx' : ''}`, `modelo-${nome}.${formato}`).catch(e => aviso(e.message, 'erro'));
}

async function importar() {
    const arq = arquivo.value.files[0];
    if (!arq) throw new Error('Escolha o arquivo.');
    const res = await api.enviarArquivo('/api/importacao/' + nome, arq);
    gravou.value = gravou.value || res.criados + res.atualizados > 0;
    r.value = res;
    arquivo.value.value = '';
    aviso(`Importação: ${res.criados} criado(s), ${res.atualizados} atualizado(s), ${res.erros} com erro.`, res.erros ? 'erro' : 'ok');
}
</script>

<template>
    <Modal :cancelado="() => gravou">
        <h2>Importar {{ nome }}</h2>
        <ol class="passos-importar suave pequeno">
            <li><strong>Baixe a planilha modelo</strong> e preencha no Excel: ela já vem com as colunas certas, exemplos e listas de escolha.</li>
            <li><strong>Salve e envie aqui</strong>, do jeito que está (.xlsx). Não precisa converter.</li>
            <li>Registro com o mesmo <strong>código externo</strong> é atualizado, não duplicado. Linha com erro é mostrada abaixo, e as outras entram.</li>
        </ol>
        <p class="pequeno"><button class="botao secundario mini" type="button" @click="baixarModelo('xlsx')">Baixar planilha modelo (Excel)</button>
            <button class="link" type="button" style="margin-left:10px" @click="baixarModelo('csv')">modelo em CSV</button> ·
            <button class="link" type="button" @click="abrirModal(MostrarLayout, { qual: nome })">Ver os campos</button></p>
        <Formulario :acao="importar" v-slot="{ enviando }">
            <div class="campo"><label for="imp-arq">Planilha (.xlsx ou .csv)</label><input id="imp-arq" ref="arquivo" name="arquivo" type="file" accept=".xlsx,.csv,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required></div>
            <div>
                <div v-if="r" class="resultado-importacao">
                    <div class="indicadores tres" style="margin-bottom:12px">
                        <div class="cartao indicador"><div class="rotulo-ind">Criados</div><div class="valor">{{ r.criados }}</div></div>
                        <div class="cartao indicador"><div class="rotulo-ind">Atualizados</div><div class="valor">{{ r.atualizados }}</div></div>
                        <div class="cartao indicador"><div class="rotulo-ind">Com erro</div><div class="valor">{{ r.erros }}</div></div>
                    </div>
                    <p v-if="r.colunasIgnoradas.length" class="pequeno suave">Colunas não reconhecidas (ignoradas): {{ r.colunasIgnoradas.join(', ') }}</p>
                    <div v-if="r.erros" class="tabela-rolagem" style="max-height:220px;overflow:auto"><table>
                        <thead><tr><th>Linha</th><th>Código</th><th>Erro</th></tr></thead>
                        <tbody><tr v-for="(i, n) in r.itens.filter(x => x.acao === 'ERRO')" :key="n"><td>{{ i.linha }}</td><td>{{ i.codigoExterno || '—' }}</td><td>{{ i.erro }}</td></tr></tbody>
                    </table></div>
                </div>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(gravou)">Fechar</button>
                <button class="botao" type="submit" :disabled="enviando">Importar</button>
            </div>
        </Formulario>
    </Modal>
</template>

<style scoped>
.passos-importar { margin: 0 0 12px; padding-left: 20px; }
.passos-importar li { margin: 4px 0; }
</style>
