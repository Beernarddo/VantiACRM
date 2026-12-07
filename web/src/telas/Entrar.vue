<!-- Entrar (#/entrar): e-mail e senha; se a conta tem verificação em duas etapas, pede o código em seguida.
     TELA DE REFERÊNCIA do porte (de telas/entrar.js) — veja componentes/LEIAME.md. -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '../api.js';
import { vFoco } from '../util/foco.js';
import MolduraPublica from '../componentes/MolduraPublica.vue';
import Formulario from '../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

const f = reactive({ email: '', senha: '' });
/** Preenchido quando o servidor pede o segundo passo (código do app autenticador ou de recuperação). */
const desafio = ref(null);
const codigo = ref('');

async function entrar() {
    const s = await api.post('/api/publico/entrar', { email: f.email, senha: f.senha });
    if (s.desafio) { codigo.value = ''; desafio.value = s.desafio; return; }
    await app.entrou(s);
}

async function confirmar() {
    await app.entrou(await api.post('/api/publico/entrar/2fa', { desafio: desafio.value, codigo: codigo.value }));
}

function voltar() {
    f.email = f.senha = '';
    desafio.value = null;
}
</script>

<template>
    <MolduraPublica>
        <template v-if="!desafio">
            <h1>Entrar</h1>
            <p class="suave">Acesse a conta da sua empresa.</p>
            <Formulario :acao="entrar" v-slot="{ enviando }">
                <div class="campo">
                    <label for="email">E-mail</label>
                    <input id="email" v-model="f.email" v-foco name="email" type="email" autocomplete="username" required>
                </div>
                <div class="campo">
                    <label for="senha">Senha</label>
                    <input id="senha" v-model="f.senha" name="senha" type="password" autocomplete="current-password" required>
                </div>
                <button class="botao largo" type="submit" :disabled="enviando">Entrar</button>
            </Formulario>
            <p class="rodape"><RouterLink to="/esqueci">Esqueci minha senha</RouterLink></p>
            <p class="rodape">Ainda não tem conta? <RouterLink to="/criar-conta">Crie a da sua empresa</RouterLink></p>
        </template>

        <template v-else>
            <h1>Verificação em duas etapas</h1>
            <p class="suave">Abra o app autenticador no celular e digite o código de 6 números da Vantia.</p>
            <Formulario :acao="confirmar" v-slot="{ enviando }">
                <div class="campo">
                    <label for="codigo">Código</label>
                    <input id="codigo" v-model="codigo" v-foco name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="9" required>
                    <div class="dica">Perdeu o celular? Use um dos códigos de recuperação (ex.: AB12-CD34).</div>
                </div>
                <button class="botao largo" type="submit" :disabled="enviando">Confirmar</button>
            </Formulario>
            <p class="rodape"><a href="#/entrar" @click.prevent="voltar">Voltar</a></p>
        </template>
    </MolduraPublica>
</template>
