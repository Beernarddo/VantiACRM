<!-- Configurações > Distribuição de leads (#/configuracoes/distribuicao, admin e gestor): rodízio automático.
     Lead novo que chega sem responsável (cadastrado pela gestão com "Rodízio automático", importado ou da
     integração) vai para o próximo da fila da primeira regra que servir. (de telas/distribuicao.js) -->
<script setup>
import { ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });

const CAMPOS = { '': 'Qualquer lead', ORIGEM: 'Origem contém', CAMPANHA: 'Campanha contém', INTERESSE: 'Interesse contém' };

// Lista fresca (não a do cache): quem acabou de entrar na equipe já aparece na fila.
const [regras, pessoas] = await Promise.all([api.get('/api/distribuicao'), api.get('/api/usuarios/resumo')]);
const nome = id => pessoas.find(p => p.id === id)?.nome || 'usuário removido';

// Cada regra ganha uma `chave` só da tela (regra nova ainda não tem id) para o v-for acompanhar a ordem.
let proxima = 0;
const comChave = r => ({
    ...r, chave: ++proxima, campo: r.campo || '', valor: r.valor || '', ativo: r.ativo !== false, usuarios: [...(r.usuarios || [])],
});
const lista = ref(regras.map(comChave));

function subir(i) {
    [lista.value[i - 1], lista.value[i]] = [lista.value[i], lista.value[i - 1]];
}
function adicionar() {
    lista.value.push(comChave({ id: null, campo: '', valor: '', usuarios: [], ativo: true }));
}
async function salvar() {
    const salvo = await api.put('/api/distribuicao', lista.value.map(r => ({
        id: r.id, campo: r.campo || null, valor: r.valor, ativo: r.ativo,
        // Na ordem da equipe (não na ordem em que foram marcados); quem saiu da equipe sai da fila.
        usuarios: pessoas.filter(p => r.usuarios.includes(p.id)).map(p => p.id),
    })));
    lista.value = salvo.map(comChave);
    aviso('Rodízio salvo.');
}
</script>

<template>
    <div class="cartao" style="max-width:880px">
        <h2>Rodízio de leads</h2>
        <p class="suave pequeno">Vale para lead novo <strong>sem responsável escolhido</strong>: cadastrado pela gestão com "Rodízio automático",
            importado de planilha ou recebido pela integração. O vendedor que cadastra continua dono do próprio lead.
            As regras são lidas de cima para baixo; a primeira que servir escolhe a fila, e o lead vai para o próximo da fila.</p>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div data-regras>
                <template v-if="lista.length">
                    <fieldset v-for="(r, i) in lista" :key="r.chave" class="regra-dist">
                        <legend>Regra {{ i + 1 }} <span v-if="r.ultimoUsuarioId" class="suave pequeno">· último a receber: {{ nome(r.ultimoUsuarioId) }}</span></legend>
                        <div class="linha-regra">
                            <select v-model="r.campo" data-campo :aria-label="'Condição da regra ' + (i + 1)">
                                <option v-for="(n, k) in CAMPOS" :key="k" :value="k">{{ n }}</option>
                            </select>
                            <input v-model="r.valor" data-valor maxlength="80" placeholder="Ex.: Site" aria-label="Valor da condição" :disabled="!r.campo">
                            <label class="tipo"><input v-model="r.ativo" type="checkbox" data-ativo><span>Ativa</span></label>
                            <button class="botao secundario mini" type="button" :disabled="i === 0" aria-label="Subir regra" @click="subir(i)">▲</button>
                            <button class="botao secundario mini" type="button" @click="lista.splice(i, 1)">Remover</button>
                        </div>
                        <div class="suave pequeno" style="margin:8px 0 4px">Fila (recebem um de cada vez):</div>
                        <div class="caixas">
                            <label v-for="p in pessoas" :key="p.id" class="tipo"><input v-model="r.usuarios" type="checkbox" data-pessoa :value="p.id"><span>{{ p.nome }}</span></label>
                        </div>
                    </fieldset>
                </template>
                <div v-else class="vazio"><strong>Rodízio desligado</strong>Crie uma regra "Qualquer lead" com a fila de vendedores para distribuir todos os leads que chegarem.</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">
                <button class="botao secundario" type="button" @click="adicionar">+ Regra</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar rodízio</button>
            </div>
        </Formulario>
    </div>
</template>
