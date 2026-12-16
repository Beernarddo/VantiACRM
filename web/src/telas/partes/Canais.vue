<!-- Configurações › WhatsApp e e-mail (admin): liga a API oficial do WhatsApp (Meta) e o envio de e-mail.
     Sem canal ligado, o "Enviar mensagem" continua abrindo o WhatsApp/e-mail do vendedor (wa.me/mailto).
     (de telas/canais.js) -->
<script setup>
import { computed, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { confirmar } from '@/util/modais.js';
import Formulario from '@/componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const sessao = useSessao();

const c = ref(await api.get('/api/canais'));
const w = computed(() => c.value.WHATSAPP);
const e = computed(() => c.value.EMAIL);
const wd = computed(() => w.value.dados || {});
const ed = computed(() => e.value.dados || {});

const fw = reactive({});
const fe = reactive({});
/** Põe nos formulários o que o servidor tem guardado (segredos nunca voltam: ficam vazios = manter). */
function preencher() {
    Object.assign(fw, { phoneNumberId: wd.value.phoneNumberId || '', numero: wd.value.numero || '', token: '', appSecret: '' });
    Object.assign(fe, { modo: ed.value.modo === 'PROPRIO' ? 'PROPRIO' : 'VANTIA', nomeRemetente: ed.value.nomeRemetente || '', host: ed.value.host || '',
        porta: ed.value.porta || 587, usuario: ed.value.usuario || '', senha: '', remetente: ed.value.remetente || '' });
}
preencher();

async function recarregar() {
    c.value = await api.get('/api/canais');
    preencher();
}

async function salvarWhats() {
    await api.put('/api/canais/whatsapp', { ...fw });
    aviso('WhatsApp salvo.');
    await recarregar();
}
async function salvarEmail() {
    await api.put('/api/canais/email', { ...fe, porta: fe.porta ? Number(fe.porta) : null, tls: true });
    aviso('E-mail salvo.');
    await recarregar();
}

const testando = ref(null);
async function testar(canal) {
    testando.value = canal;
    try { aviso((await api.post(`/api/canais/${canal}/testar`)).resultado); }
    catch (err) { aviso(err.message, 'erro'); }
    finally { testando.value = null; }
}
async function desligar(canal) {
    if (!await confirmar('Desligar?', 'As mensagens voltam a abrir no app do vendedor (wa.me / e-mail). A configuração fica guardada.', 'Desligar')) return;
    try { await api.del('/api/canais/' + canal); await recarregar(); }
    catch (err) { aviso(err.message, 'erro'); }
}
async function copiar(texto) {
    try { await navigator.clipboard.writeText(texto); aviso('Copiado.'); } catch { }
}
</script>

<template>
    <div class="grade-2" style="align-items:start">
        <div class="cartao">
            <h2>WhatsApp <template v-if="w.configurado"><span v-if="w.ativo" class="selo verde">Ligado</span><span v-else class="selo cinza">Desligado</span></template></h2>
            <p class="suave pequeno">Usa a <strong>API oficial do WhatsApp</strong> (WhatsApp Business Platform, da Meta). As mensagens saem do número
                da empresa, as respostas dos clientes chegam em <strong>Conversas</strong> e ficam no histórico.</p>
            <details class="passos"><summary>Como conseguir os dados na Meta</summary>
                <ol class="pequeno">
                    <li>Em <strong>developers.facebook.com</strong>, crie um app do tipo "Empresa" e adicione o produto <strong>WhatsApp</strong>.</li>
                    <li>Em WhatsApp › Configuração da API, cadastre e verifique o número da empresa. Copie o <strong>Phone number ID</strong>.</li>
                    <li>No Gerenciador de Negócios, crie um <strong>usuário do sistema</strong> com permissão whatsapp_business_messaging e gere um
                        <strong>token permanente</strong>.</li>
                    <li>Em Configurações do app › Básico, copie a <strong>Chave secreta do app</strong> (App Secret).</li>
                    <li>Salve aqui. Depois, em WhatsApp › Configuração, cole a <strong>URL do webhook</strong> e o <strong>token de verificação</strong>
                        que aparecem abaixo e assine o campo <strong>messages</strong>.</li>
                </ol>
            </details>
            <p v-if="w.configurado && wd.faltaAppSecret" class="pequeno aviso-exige" role="alert">Falta a <strong>chave secreta do app (App Secret)</strong>.
                Sem ela o Vantia não consegue conferir que as mensagens vieram mesmo da Meta e <strong>recusa as mensagens recebidas</strong>.
                Preencha o campo abaixo e salve.</p>
            <Formulario :acao="salvarWhats" v-slot="{ enviando }">
                <div class="grade-2 compacta">
                    <div class="campo"><label for="cw-id">Phone number ID</label><input id="cw-id" v-model="fw.phoneNumberId" name="phoneNumberId" inputmode="numeric" required></div>
                    <div class="campo"><label for="cw-num">Número (para mostrar)</label><input id="cw-num" v-model="fw.numero" name="numero" placeholder="(11) 4000-0000"></div>
                </div>
                <div class="campo"><label for="cw-tok">Token de acesso permanente</label>
                    <input id="cw-tok" v-model="fw.token" name="token" type="password" autocomplete="off" :placeholder="wd.tokenFinal ? 'guardado ' + wd.tokenFinal + ' (deixe vazio para manter)' : ''"></div>
                <div class="campo"><label for="cw-sec">Chave secreta do app (App Secret)</label>
                    <input id="cw-sec" v-model="fw.appSecret" name="appSecret" type="password" autocomplete="off" :required="!wd.appSecretFinal"
                        :placeholder="wd.appSecretFinal ? 'guardada ' + wd.appSecretFinal + ' (deixe vazio para manter)' : ''">
                    <div class="dica">Obrigatória: é ela que confere que cada mensagem recebida veio mesmo da Meta.</div></div>
                <div class="botoes" style="justify-content:flex-start">
                    <button class="botao" type="submit" :disabled="enviando">Salvar WhatsApp</button>
                    <button v-if="w.configurado" class="botao secundario" type="button" :disabled="testando === 'WHATSAPP'" @click="testar('WHATSAPP')">Testar conexão</button>
                    <button v-if="w.configurado && w.ativo" class="botao perigo" type="button" @click="desligar('WHATSAPP')">Desligar</button>
                </div>
            </Formulario>
            <div v-if="w.configurado" class="webhook-caixa">
                <div class="pequeno suave">URL do webhook (cole na Meta)</div>
                <code @click="copiar(w.webhookUrl)">{{ w.webhookUrl }}</code>
                <div class="pequeno suave" style="margin-top:8px">Token de verificação</div>
                <code @click="copiar(w.verifyToken)">{{ w.verifyToken }}</code>
                <p class="pequeno suave" style="margin:8px 0 0">Clique para copiar. O endereço precisa ser público (https) para a Meta alcançar.</p>
            </div>
        </div>

        <div class="cartao">
            <h2>E-mail <template v-if="e.configurado"><span v-if="e.ativo" class="selo verde">Ligado</span><span v-else class="selo cinza">Desligado</span></template></h2>
            <p class="suave pequeno">E-mails para clientes saem pelo Vantia e ficam na conversa. A resposta do cliente vai direto para a caixa do vendedor
                (o "responder para" é o e-mail dele).</p>
            <Formulario :acao="salvarEmail" v-slot="{ enviando }">
                <div class="tipos" role="radiogroup" aria-label="Servidor de e-mail" style="margin-bottom:12px">
                    <label class="tipo"><input v-model="fe.modo" type="radio" name="modo" value="VANTIA"><span>Servidor da Vantia</span></label>
                    <label class="tipo"><input v-model="fe.modo" type="radio" name="modo" value="PROPRIO"><span>Servidor da minha empresa (SMTP)</span></label>
                </div>
                <p v-if="!ed.vantiaConfigurado" class="pequeno aviso-exige">O servidor da Vantia ainda não foi configurado neste ambiente: os e-mails ficam registrados, mas não saem.</p>
                <div class="campo"><label for="ce-nome">Nome do remetente</label><input id="ce-nome" v-model="fe.nomeRemetente" name="nomeRemetente" maxlength="80" :placeholder="sessao.empresa.nome"></div>
                <div :hidden="fe.modo !== 'PROPRIO'">
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="ce-host">Servidor SMTP</label><input id="ce-host" v-model="fe.host" name="host" placeholder="smtp.gmail.com"></div>
                        <div class="campo"><label for="ce-porta">Porta</label><input id="ce-porta" v-model="fe.porta" name="porta" inputmode="numeric">
                            <div class="dica">587, 465, 25 ou 2525.</div></div>
                    </div>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="ce-user">Usuário</label><input id="ce-user" v-model="fe.usuario" name="usuario" autocomplete="off"></div>
                        <div class="campo"><label for="ce-senha">Senha</label><input id="ce-senha" v-model="fe.senha" name="senha" type="password" autocomplete="new-password"
                            :placeholder="ed.senhaFinal ? 'guardada (vazio = manter)' : ''"></div>
                    </div>
                    <div class="campo"><label for="ce-rem">E-mail remetente</label><input id="ce-rem" v-model="fe.remetente" name="remetente" type="email" placeholder="vendas@suaempresa.com.br"></div>
                </div>
                <div class="botoes" style="justify-content:flex-start">
                    <button class="botao" type="submit" :disabled="enviando">Salvar e-mail</button>
                    <button v-if="e.configurado" class="botao secundario" type="button" :disabled="testando === 'EMAIL'" @click="testar('EMAIL')">Enviar teste para mim</button>
                    <button v-if="e.configurado && e.ativo" class="botao perigo" type="button" @click="desligar('EMAIL')">Desligar</button>
                </div>
            </Formulario>
        </div>
    </div>
</template>
