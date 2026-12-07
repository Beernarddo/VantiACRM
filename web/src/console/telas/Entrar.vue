<!-- Entrar no Console: e-mail e senha e, em seguida, o código do app autenticador. No primeiro acesso a pessoa
     configura a verificação em duas etapas aqui mesmo (QR code), porque no Console ela é obrigatória.
     Emite `entrou` com a sessão ({ token, trocarSenha }). -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { post } from '../api.js';
import { vFoco } from '../../util/foco.js';
import Formulario from '../../componentes/Formulario.vue';

const emit = defineEmits(['entrou']);

const f = reactive({ email: '', senha: '' });
/** Resposta do servidor que pede o código: { desafio } ou, no primeiro acesso, { configurar, segredo, qrSvg }. */
const etapa = ref(null);
const codigo = ref('');
const configurando = computed(() => !!etapa.value?.configurar);
// O QR vem pronto do servidor (SVG): entra como imagem, não como HTML.
const qrSrc = computed(() => (etapa.value?.qrSvg ? 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(etapa.value.qrSvg) : ''));

function passo(r) {
    if (r.token) { emit('entrou', r); return; }
    codigo.value = '';
    etapa.value = r;
}

async function entrar() {
    passo(await post('/publico/entrar', { email: f.email, senha: f.senha }));
}

async function confirmar() {
    passo(await post(configurando.value ? '/publico/configurar-2fa' : '/publico/codigo',
        { desafio: etapa.value.configurar || etapa.value.desafio, codigo: codigo.value }));
}

function voltar() {
    f.email = f.senha = '';
    etapa.value = null;
}
</script>

<template>
    <div class="publico">
        <section class="publico-marca">
            <div class="nome"><img src="/img/simbolo-negativo.svg" alt=""> Vantia <span>Console</span></div>
            <div>
                <h1>Área da <em>equipe Vantia</em>.</h1>
                <p>Contas dos clientes, planos, módulos liberados e suporte. Clientes não têm acesso a esta página.</p>
            </div>
            <div class="pequeno" style="color:#A7ADB8">Vantia Tech</div>
        </section>
        <section class="publico-form">
            <div class="caixa">
                <template v-if="!etapa">
                    <h1>Entrar no Console</h1>
                    <Formulario :acao="entrar" v-slot="{ enviando }">
                        <div class="campo"><label for="email">E-mail</label><input id="email" v-model="f.email" v-foco name="email" type="email" autocomplete="username" required></div>
                        <div class="campo"><label for="senha">Senha</label><input id="senha" v-model="f.senha" name="senha" type="password" autocomplete="current-password" required></div>
                        <button class="botao largo" type="submit" :disabled="enviando">Entrar</button>
                    </Formulario>
                </template>
                <template v-else>
                    <h1>{{ configurando ? 'Configure a verificação em duas etapas' : 'Verificação em duas etapas' }}</h1>
                    <template v-if="configurando">
                        <p class="suave">No Console ela é obrigatória. Leia o QR code com o app autenticador do celular
                            (Google Authenticator, Microsoft Authenticator, Authy…) e digite o código.</p>
                        <div class="qr-2fa" style="margin:0 auto 8px"><img :src="qrSrc" alt="QR code" style="width:100%;height:100%;display:block"></div>
                        <p class="pequeno suave" style="text-align:center">Sem câmera? Chave: <span class="segredo-2fa">{{ etapa.segredo }}</span></p>
                    </template>
                    <p v-else class="suave">Digite o código de 6 números do app autenticador.</p>
                    <!-- A chave muda a cada etapa: o campo do código nasce de novo e recebe o foco. -->
                    <Formulario :key="etapa.configurar || etapa.desafio" :acao="confirmar" v-slot="{ enviando }">
                        <div class="campo"><label for="codigo">Código</label><input id="codigo" v-model="codigo" v-foco name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required></div>
                        <button class="botao largo" type="submit" :disabled="enviando">Confirmar</button>
                    </Formulario>
                    <p class="rodape"><a href="#" @click.prevent="voltar">Voltar</a></p>
                </template>
            </div>
        </section>
    </div>
</template>
