<!-- Configurações > Meu perfil (#/configuracoes/perfil, todos): aparência, nome, senha, verificação em duas
     etapas, avisos neste aparelho (Web Push) e o app no celular. (de telas/conta.js) -->
<script setup>
import { computed, inject, onUnmounted, reactive, ref } from 'vue';
import { api, sessao as tokens } from '../../api.js';
import { useSessao } from '../../lojas/sessao.js';
import { aviso } from '../../util/aviso.js';
import { NOME_PAPEL } from '../../util/formato.js';
import { TEMAS, temaAtual, aplicarTema } from '../../util/tema.js';
import { podeInstalar, instalar, jaInstalado, quandoMudar } from '../../util/instalar.js';
import { vFoco } from '../../util/foco.js';
import { useEnvio } from '../../util/envio.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

// Guardado na abertura: ao sair, a sessão some antes de a tela sair da frente.
const u = sessao.usuario;
const ios = /iPhone|iPad|iPod/.test(navigator.userAgent);

// ---------- aparência ----------
const tema = ref(temaAtual());
function trocarTema() {
    aplicarTema(tema.value);
    aviso('Tema: ' + TEMAS[tema.value] + '.');
}

// ---------- nome e senha ----------
const nome = ref(u.nome);
async function salvarNome() {
    await api.put('/api/eu', { nome: nome.value });
    aviso('Nome salvo.');
    await app.recarregarEu();
}

const senha = reactive({ atual: '', nova: '', confirma: '' });
async function trocarSenha() {
    if (senha.nova !== senha.confirma) throw new Error('As duas senhas novas não são iguais.');
    // Trocar a senha encerra as outras sessões; esta continua com o token novo que o servidor devolve.
    const r = await api.put('/api/eu/senha', { atual: senha.atual, nova: senha.nova });
    if (r?.token) tokens.salvar(r.token);
    Object.assign(senha, { atual: '', nova: '', confirma: '' });
    aviso('Senha trocada. Os outros aparelhos em que você estava logado foram desconectados.');
}

// ---------- verificação em duas etapas: ligar (QR code + código) e desligar (com a senha) ----------
const ligada = computed(() => !!sessao.usuario?.doisFatores);
/** 'inicio' (situação + botão), 'ligando' (QR code + código) ou 'codigos' (códigos de recuperação). */
const fase2fa = ref('inicio');
const inicio2fa = ref(null);          // { qrSvg, segredo }
const codigo2fa = ref('');
const codigosRecuperacao = ref([]);
const senha2fa = ref('');
// O formulário do código tem um parágrafo antes da caixa de erro: usa o envio direto (não o <Formulario>).
const envio2fa = reactive(useEnvio());
// O QR code vem do servidor como SVG: entra como imagem (não como HTML), então nada dele é executado.
const qrSrc = computed(() => (inicio2fa.value ? 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(inicio2fa.value.qrSvg) : ''));

async function ligar2fa() {
    try {
        inicio2fa.value = await api.post('/api/eu/2fa');
        codigo2fa.value = '';
        envio2fa.erro = '';
        fase2fa.value = 'ligando';
    } catch (e) {
        aviso(e.message, 'erro');
    }
}
async function ativar2fa() {
    const r = await api.post('/api/eu/2fa/ativar', { codigo: codigo2fa.value });
    if (r.token) tokens.salvar(r.token);   // as outras sessões caem; esta segue com o token novo
    await app.recarregarEu(false);
    codigosRecuperacao.value = r.codigosRecuperacao;
    fase2fa.value = 'codigos';
}
async function copiarCodigos() {
    try { await navigator.clipboard.writeText('Vantia CRM - códigos de recuperação\n' + codigosRecuperacao.value.join('\n')); aviso('Copiado.'); }
    catch { aviso('Não deu para copiar. Selecione os códigos e copie.', 'erro'); }
}
async function desligar2fa() {
    const r = await api.post('/api/eu/2fa/desativar', { senha: senha2fa.value });
    if (r?.token) tokens.salvar(r.token);
    await app.recarregarEu(false);
    aviso('Verificação em duas etapas desligada.');
    senha2fa.value = '';
    fase2fa.value = 'inicio';
}

// ---------- avisos neste aparelho (Web Push): tarefa chegando na hora e mensagem nova de cliente ----------
const suporta = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
const instaladoComoApp = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
// O registro e a inscrição são objetos do navegador: ficam fora da reatividade do Vue.
let registro = null;
let inscricao = null;
/** null enquanto carrega (o cartão fica vazio, como na tela antiga). */
const avisos = ref(null);             // { inscrito, aparelhos, chave, negado }
const ligandoAvisos = ref(false);

/** Chave VAPID (base64url) no formato que o pushManager.subscribe espera. */
const chaveBytes = b64 => {
    const s = atob((b64 + '='.repeat((4 - b64.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(s, c => c.charCodeAt(0));
};

async function carregarAvisos() {
    let estado = { aparelhos: 0 };
    registro = null;
    inscricao = null;
    if (suporta) {
        registro = await navigator.serviceWorker.getRegistration('/').catch(() => null) || await navigator.serviceWorker.register('/sw.js').catch(() => null);
        inscricao = registro ? await registro.pushManager.getSubscription().catch(() => null) : null;
        estado = await api.get('/api/push').catch(() => estado);
    }
    avisos.value = {
        inscrito: !!inscricao, aparelhos: estado.aparelhos, chave: estado.chave,
        negado: suporta && Notification.permission === 'denied',
    };
    ligandoAvisos.value = false;
}
carregarAvisos();                     // sem esperar: o resto da tela aparece antes

async function ligarAvisos() {
    ligandoAvisos.value = true;
    try {
        if (await Notification.requestPermission() !== 'granted') throw new Error('Sem permissão para avisar. Clique em "Permitir" quando o navegador perguntar.');
        const s = await registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: chaveBytes(avisos.value.chave) });
        const j = s.toJSON();
        await api.post('/api/push/inscricoes', { endpoint: j.endpoint, keys: j.keys, aparelho: navigator.userAgent.slice(0, 160) });
        aviso('Avisos ligados neste aparelho.');
    } catch (e) {
        aviso(e.message || 'Não foi possível ligar os avisos.', 'erro');
    }
    carregarAvisos();
}
async function testarAvisos() {
    try {
        const r = await api.post('/api/push/teste');
        aviso(r.aparelhos ? 'Aviso enviado. Deve aparecer em alguns segundos.' : 'Nenhum aparelho ligado.');
    } catch (e) {
        aviso(e.message, 'erro');
    }
}
async function desligarAvisos() {
    await api.post('/api/push/inscricoes/remover', { endpoint: inscricao.endpoint }).catch(() => null);
    await inscricao.unsubscribe().catch(() => null);
    aviso('Avisos desligados neste aparelho.');
    carregarAvisos();
}

// ---------- app no celular: instalar (Chrome/Edge/Android) ou o passo a passo do iPhone ----------
const app_ = reactive({ instalado: jaInstalado(), pode: podeInstalar() });
const lerApp = () => { app_.instalado = jaInstalado(); app_.pode = podeInstalar(); };
const pararDeOuvir = quandoMudar(lerApp);
onUnmounted(pararDeOuvir);
async function instalarApp() {
    if (await instalar()) aviso('Vantia instalado. Procure o ícone na tela inicial.');
    lerApp();
}
</script>

<template>
    <p class="suave">{{ u.email }} · {{ NOME_PAPEL[u.papel] }}</p>
    <div class="cartao">
        <h2>Aparência</h2>
        <p class="suave pequeno">Vale para este navegador.</p>
        <div class="tipos" role="radiogroup" aria-label="Tema">
            <label v-for="(rotulo, k) in TEMAS" :key="k" class="tipo"><input v-model="tema" type="radio" name="tema" :value="k" @change="trocarTema"><span>{{ rotulo }}</span></label>
        </div>
    </div>
    <div class="grade-2">
        <div class="cartao">
            <h2>Seu nome</h2>
            <Formulario :acao="salvarNome" v-slot="{ enviando }" data-nome>
                <div class="campo"><label for="nome">Nome</label><input id="nome" v-model="nome" name="nome" maxlength="120" required></div>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </Formulario>
        </div>
        <div class="cartao">
            <h2>Trocar senha</h2>
            <Formulario :acao="trocarSenha" v-slot="{ enviando }" data-senha>
                <div class="campo"><label for="atual">Senha atual</label><input id="atual" v-model="senha.atual" name="atual" type="password" autocomplete="current-password" required></div>
                <div class="campo"><label for="nova">Nova senha</label><input id="nova" v-model="senha.nova" name="nova" type="password" autocomplete="new-password" required>
                    <div class="dica">Pelo menos 8 caracteres, com letras e números.</div></div>
                <div class="campo"><label for="confirma">Repita a nova senha</label><input id="confirma" v-model="senha.confirma" name="confirma" type="password" autocomplete="new-password" required></div>
                <button class="botao" type="submit" :disabled="enviando">Trocar senha</button>
            </Formulario>
        </div>
    </div>

    <div class="cartao" data-2fa>
        <template v-if="fase2fa === 'ligando'">
            <h2>Ligar verificação em duas etapas</h2>
            <div class="grade-2" style="align-items:start">
                <div>
                    <p><strong>1.</strong> No app autenticador do celular, toque em "+" e leia este QR code.</p>
                    <div class="qr-2fa"><img :src="qrSrc" alt="QR code" style="width:100%;height:100%;display:block"></div>
                    <p class="pequeno suave">Sem câmera? Digite esta chave no app:<br><span class="segredo-2fa">{{ inicio2fa.segredo }}</span></p>
                </div>
                <form novalidate @submit.prevent="envio2fa.enviar(ativar2fa)">
                    <p><strong>2.</strong> Digite o código de 6 números que o app mostra.</p>
                    <div class="erro-form" role="alert">{{ envio2fa.erro }}</div>
                    <div class="campo"><label for="a2-codigo">Código</label><input id="a2-codigo" v-model="codigo2fa" v-foco name="codigo" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required></div>
                    <div class="botoes" style="justify-content:flex-start">
                        <button class="botao" type="submit" :disabled="envio2fa.enviando">Confirmar e ligar</button>
                        <button class="botao secundario" type="button" @click="fase2fa = 'inicio'">Cancelar</button>
                    </div>
                </form>
            </div>
        </template>
        <template v-else-if="fase2fa === 'codigos'">
            <h2>Verificação ligada <span class="selo verde">Ligada</span></h2>
            <p><strong>Guarde estes códigos de recuperação</strong> num lugar seguro (fora do celular). Se perder o celular,
                cada código vale para entrar uma vez. Eles aparecem só agora.</p>
            <div class="codigos-rec"><span v-for="c in codigosRecuperacao" :key="c">{{ c }}</span></div>
            <div class="botoes" style="justify-content:flex-start">
                <button class="botao secundario" type="button" @click="copiarCodigos">Copiar códigos</button>
                <button class="botao" type="button" @click="fase2fa = 'inicio'">Pronto, guardei</button>
            </div>
        </template>
        <template v-else>
            <h2>Verificação em duas etapas <span v-if="ligada" class="selo verde">Ligada</span><span v-else class="selo cinza">Desligada</span></h2>
            <p class="suave pequeno">{{ ligada
                ? 'Para entrar, além da senha, o sistema pede o código do app autenticador do seu celular.'
                : 'Protege a conta mesmo se alguém descobrir sua senha: para entrar, também é preciso o código que aparece no app autenticador do celular (Google Authenticator, Microsoft Authenticator, Authy…).' }}</p>
            <Formulario v-if="ligada" :acao="desligar2fa" v-slot="{ enviando }" data-desligar style="max-width:420px">
                <div class="campo"><label for="d2-senha">Sua senha, para desligar</label><input id="d2-senha" v-model="senha2fa" name="senha" type="password" autocomplete="current-password" required></div>
                <button class="botao perigo" type="submit" :disabled="enviando">Desligar verificação</button>
            </Formulario>
            <button v-else class="botao" type="button" @click="ligar2fa">Ligar verificação em duas etapas</button>
        </template>
    </div>

    <div class="cartao" data-avisos>
        <template v-if="avisos">
            <h2>Avisos neste aparelho <span v-if="avisos.inscrito" class="selo verde">Ligados</span><span v-else class="selo cinza">Desligados</span></h2>
            <p class="suave pequeno">Avisa no celular ou no computador, mesmo com o Vantia fechado: tarefa chegando na hora e mensagem nova de cliente no WhatsApp.
                {{ avisos.aparelhos ? `Você tem ${avisos.aparelhos} aparelho(s) com avisos ligados.` : '' }}</p>
            <p v-if="!suporta" class="pequeno aviso-exige">{{ ios && !instaladoComoApp
                ? 'No iPhone, primeiro instale o Vantia: toque em Compartilhar › "Adicionar à Tela de Início", abra pelo ícone e volte aqui.'
                : 'Este navegador não aceita avisos. Use o Chrome, Edge, Firefox ou Safari atualizado.' }}</p>
            <p v-else-if="avisos.negado" class="pequeno aviso-exige">Os avisos foram bloqueados neste navegador. Libere em Configurações do site › Notificações e recarregue.</p>
            <div v-else-if="avisos.inscrito" class="botoes" style="justify-content:flex-start">
                <button class="botao secundario" type="button" @click="testarAvisos">Mandar aviso de teste</button>
                <button class="botao perigo" type="button" @click="desligarAvisos">Desligar neste aparelho</button></div>
            <button v-else class="botao" type="button" :disabled="ligandoAvisos" @click="ligarAvisos">Ligar avisos neste aparelho</button>
        </template>
    </div>

    <div class="cartao" data-app>
        <h2>App no celular <span v-if="app_.instalado" class="selo verde">Instalado</span></h2>
        <p class="suave pequeno">O Vantia funciona como app: ícone na tela inicial, abre em tela cheia e recebe os avisos.</p>
        <p v-if="app_.instalado" class="pequeno">Você já está usando o app instalado.</p>
        <button v-else-if="app_.pode" class="botao" type="button" @click="instalarApp">Instalar o Vantia</button>
        <p v-else-if="ios" class="pequeno">No iPhone: abra no <strong>Safari</strong>, toque em <strong>Compartilhar</strong> e depois em <strong>Adicionar à Tela de Início</strong>.</p>
        <p v-else class="pequeno">No celular, abra o Vantia no Chrome e use o menu <strong>⋮ › Instalar app</strong> (ou "Adicionar à tela inicial").</p>
    </div>
</template>
