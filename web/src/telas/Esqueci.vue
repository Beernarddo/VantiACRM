<!-- "Esqueci minha senha" (#/esqueci): manda um link por e-mail (vale 1 hora). Com a prop `redefinir`
     (#/redefinir/{token}, o link do e-mail), cria a senha nova. (de telas/esqueci.js) -->
<script setup>
import { reactive, ref } from 'vue';
import { api } from '../api.js';
import { vFoco } from '../util/foco.js';
import MolduraPublica from '../componentes/MolduraPublica.vue';
import Formulario from '../componentes/Formulario.vue';

const props = defineProps({
    params: { type: Array, default: () => [] },
    /** true na rota #/redefinir/{token}. */
    redefinir: Boolean,
});

const token = props.params[0] || '';
const f = reactive({ email: '', senha: '', confirma: '' });
/** Depois de enviar: a tela troca o formulário pela mensagem. */
const feito = ref(false);
const emailEnviado = ref('');

async function pedirLink() {
    await api.post('/api/publico/esqueci', { email: f.email });
    emailEnviado.value = f.email;
    feito.value = true;
}

async function salvarSenha() {
    if (f.senha !== f.confirma) throw new Error('As duas senhas não são iguais.');
    await api.post('/api/publico/redefinir', { token, senha: f.senha });
    feito.value = true;
}
</script>

<template>
    <MolduraPublica>
        <template v-if="!redefinir">
            <template v-if="!feito">
                <h1>Esqueci minha senha</h1>
                <p class="suave">Digite o e-mail da sua conta. Mandamos um link para você criar uma senha nova.</p>
                <Formulario :acao="pedirLink" v-slot="{ enviando }">
                    <div class="campo"><label for="email">E-mail</label>
                        <input id="email" v-model="f.email" v-foco name="email" type="email" autocomplete="username" required></div>
                    <button class="botao largo" type="submit" :disabled="enviando">Enviar link</button>
                </Formulario>
                <p class="rodape"><RouterLink to="/entrar">Voltar para entrar</RouterLink></p>
            </template>
            <template v-else>
                <h1>Confira seu e-mail</h1>
                <p>Se <strong>{{ emailEnviado }}</strong> tem conta no Vantia, o link para criar a nova senha chega em alguns minutos.
                    Ele vale por 1 hora. Olhe também a caixa de spam.</p>
                <p class="rodape"><RouterLink to="/entrar">Voltar para entrar</RouterLink></p>
            </template>
        </template>

        <template v-else>
            <template v-if="!feito">
                <h1>Criar nova senha</h1>
                <Formulario :acao="salvarSenha" v-slot="{ enviando }">
                    <div class="campo"><label for="senha">Nova senha</label>
                        <input id="senha" v-model="f.senha" v-foco name="senha" type="password" autocomplete="new-password" required>
                        <div class="dica">Pelo menos 8 caracteres, com letras e números.</div></div>
                    <div class="campo"><label for="confirma">Repita a nova senha</label>
                        <input id="confirma" v-model="f.confirma" name="confirma" type="password" autocomplete="new-password" required></div>
                    <button class="botao largo" type="submit" :disabled="enviando">Salvar senha</button>
                </Formulario>
                <p class="rodape"><RouterLink to="/esqueci">Pedir outro link</RouterLink></p>
            </template>
            <template v-else>
                <h1>Senha criada</h1>
                <p>Pronto. Agora entre com o seu e-mail e a senha nova.</p>
                <RouterLink class="botao largo" to="/entrar">Entrar</RouterLink>
            </template>
        </template>
    </MolduraPublica>
</template>
