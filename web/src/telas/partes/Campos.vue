<!-- Configurações > Campos personalizados (#/configuracoes/campos, suporte Vantia): campos próprios para clientes,
     contatos, leads e oportunidades. (de telas/campos.js) -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import { esquecerCampos } from '../../util/dados.js';
import { confirmar } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });

const ENTIDADES = { CLIENTE: 'Clientes', CONTATO: 'Contatos', LEAD: 'Leads', OPORTUNIDADE: 'Oportunidades' };
const TIPOS = { TEXTO: 'Texto', NUMERO: 'Número', DATA: 'Data', LISTA: 'Lista de opções', SIM_NAO: 'Sim / Não' };

const campos = ref(await api.get('/api/campos'));
const daEntidade = ent => campos.value.filter(c => c.entidade === ent);

async function recarregar() {
    esquecerCampos();
    campos.value = await api.get('/api/campos');
}

// ---------- formulário (novo / editar) ----------
/** null = fechado; { campo } = aberto (campo null = novo). */
const aberto = ref(null);
const f = reactive({ entidade: 'CLIENTE', tipo: 'TEXTO', nome: '', opcoes: '', obrigatorio: false });

function abrirForm(c = null) {
    Object.assign(f, {
        entidade: c?.entidade || 'CLIENTE', tipo: c?.tipo || 'TEXTO', nome: c?.nome || '',
        opcoes: (c?.opcoes || []).join('\n'), obrigatorio: !!c?.obrigatorio,
    });
    aberto.value = { campo: c };
}

async function salvar() {
    const c = aberto.value.campo;
    // Entidade e tipo não mudam depois de criado. As opções vão como texto (uma por linha), como antes.
    const corpo = { entidade: c?.entidade || f.entidade, tipo: c?.tipo || f.tipo, nome: f.nome, opcoes: f.opcoes, obrigatorio: f.obrigatorio };
    if (c) await api.put('/api/campos/' + c.id, corpo); else await api.post('/api/campos', corpo);
    aberto.value = null;
    aviso('Campo salvo.');
    recarregar();
}

async function remover(c) {
    if (!await confirmar('Remover campo', `"${c.nome}" sai dos formulários e das fichas. Os valores já preenchidos ficam guardados.`, 'Remover', true)) return;
    try { await api.del('/api/campos/' + c.id); aviso('Campo removido.'); recarregar(); }
    catch (e) { aviso(e.message, 'erro'); }
}
</script>

<template>
    <div class="cabecalho" style="margin-bottom:12px">
        <p class="suave" style="margin:0">Crie os campos que o seu negócio precisa (ex.: "Velocidade contratada", "Nº de linhas", "Data da visita").
            Eles aparecem nos formulários e nas fichas.</p>
        <button class="botao" type="button" data-novo @click="abrirForm()">Novo campo</button>
    </div>
    <div class="grade-2" style="align-items:start">
        <section v-for="(nome, ent) in ENTIDADES" :key="ent" class="cartao">
            <h2>{{ nome }}</h2>
            <ul v-if="daEntidade(ent).length" class="atividades">
                <li v-for="c in daEntidade(ent)" :key="c.id" class="atividade"><div class="corpo">
                    <strong>{{ c.nome }}</strong> <span v-if="c.obrigatorio" class="selo ambar">obrigatório</span>
                    <div class="suave pequeno">{{ TIPOS[c.tipo] }}{{ c.tipo === 'LISTA' ? ': ' + c.opcoes.join(', ') : '' }}</div>
                </div>
                <button class="botao secundario mini" type="button" @click="abrirForm(c)">Editar</button>
                <button class="botao perigo mini" type="button" @click="remover(c)">Remover</button></li>
            </ul>
            <p v-else class="suave">Nenhum campo extra.</p>
        </section>
    </div>

    <Modal v-if="aberto" @fechar="aberto = null">
        <h2>{{ aberto.campo ? 'Editar campo' : 'Novo campo' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="grade-2 compacta">
                <div class="campo"><label for="cp-ent">Onde aparece</label>
                    <select id="cp-ent" v-model="f.entidade" name="entidade" :disabled="!!aberto.campo">
                        <option v-for="(n, k) in ENTIDADES" :key="k" :value="k">{{ n }}</option>
                    </select></div>
                <div class="campo"><label for="cp-tipo">Tipo</label>
                    <select id="cp-tipo" v-model="f.tipo" name="tipo" :disabled="!!aberto.campo">
                        <option v-for="(n, k) in TIPOS" :key="k" :value="k">{{ n }}</option>
                    </select></div>
            </div>
            <div class="campo"><label for="cp-nome">Nome do campo</label><input id="cp-nome" v-model="f.nome" name="nome" maxlength="60" required></div>
            <div v-show="f.tipo === 'LISTA'" class="campo" data-opcoes><label for="cp-op">Opções (uma por linha)</label><textarea id="cp-op" v-model="f.opcoes" name="opcoes" rows="4"></textarea></div>
            <label class="tipo" style="margin-bottom:12px"><input v-model="f.obrigatorio" type="checkbox" name="obrigatorio"><span>Obrigatório</span></label>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="aberto = null">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
