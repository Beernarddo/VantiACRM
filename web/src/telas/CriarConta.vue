<!-- Criar conta (#/criar-conta): a empresa nasce com quem cadastra como administrador (de telas/criar-conta.js). -->
<script setup>
import { computed, inject, reactive, ref } from 'vue';
import { api } from '../api.js';
import { vFoco } from '../util/foco.js';
import MolduraPublica from '../componentes/MolduraPublica.vue';
import Formulario from '../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

// Modelo de partida: o CRM já nasce com menu, campos e funil do tipo de negócio.
const segmentos = await api.get('/api/publico/segmentos').catch(() => []);
const f = reactive({ empresa: '', segmento: segmentos[0]?.codigo ?? '', nome: '', email: '', senha: '' });
/** Depois que a pessoa troca o tipo de negócio, a dica ganha o "Dá para mudar depois." (como na tela antiga). */
const trocouSegmento = ref(false);
const dicaSegmento = computed(() => {
    if (!trocouSegmento.value) return segmentos[0]?.descricao;
    return (segmentos.find(s => s.codigo === f.segmento)?.descricao || '') + ' Dá para mudar depois.';
});

async function criar() {
    const corpo = { empresa: f.empresa, nome: f.nome, email: f.email, senha: f.senha };
    if (segmentos.length) corpo.segmento = f.segmento;
    await app.entrou(await api.post('/api/publico/cadastro', corpo));
}
</script>

<template>
    <MolduraPublica>
        <h1>Criar conta</h1>
        <p class="suave">Você será o administrador e depois convida a sua equipe.</p>
        <Formulario :acao="criar" v-slot="{ enviando }">
            <div class="campo">
                <label for="empresa">Nome da empresa</label>
                <input id="empresa" v-model="f.empresa" v-foco name="empresa" autocomplete="organization" maxlength="160" required>
            </div>
            <div v-if="segmentos.length" class="campo">
                <label for="segmento">Tipo de negócio</label>
                <select id="segmento" v-model="f.segmento" name="segmento" @change="trocouSegmento = true">
                    <option v-for="s in segmentos" :key="s.codigo" :value="s.codigo">{{ s.nome }}</option>
                </select>
                <div class="dica" data-seg-dica>{{ dicaSegmento }}</div>
            </div>
            <div class="campo">
                <label for="nome">Seu nome</label>
                <input id="nome" v-model="f.nome" name="nome" autocomplete="name" maxlength="120" required>
            </div>
            <div class="campo">
                <label for="email">Seu e-mail</label>
                <input id="email" v-model="f.email" name="email" type="email" autocomplete="email" maxlength="160" required>
            </div>
            <div class="campo">
                <label for="senha">Senha</label>
                <input id="senha" v-model="f.senha" name="senha" type="password" autocomplete="new-password" required>
                <div class="dica">Pelo menos 8 caracteres, com letras e números.</div>
            </div>
            <button class="botao largo" type="submit" :disabled="enviando">Criar conta</button>
        </Formulario>
        <p class="rodape">Já tem conta? <RouterLink to="/entrar">Entrar</RouterLink></p>
    </MolduraPublica>
</template>
