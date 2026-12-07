<!-- Modal "Nova conexão" / "Editar conexão" (Integrações > Conectar o seu sistema): endereço do sistema do
     cliente e como o Vantia entra nele. abrirModal(FormConexao, { conexao }) -> conexão salva | null -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ conexao: { type: Object, default: null } });
const { fechar } = useModal();
const c = props.conexao;

const f = reactive({
    nome: c?.nome || '', urlBase: c?.urlBase || '', autenticacao: c?.autenticacao || 'CABECALHO',
    cabecalho: c?.cabecalho || 'X-Api-Key', chave: '',
    loginCaminho: c?.loginCaminho || '/api/auth/login', loginCampo: c?.loginCampo || 'token',
    campoUsuario: 'usuario', usuario: '', campoSenha: 'senha', senha: '',
});
// Na edição, o segredo guardado não volta para a tela: em branco = manter.
const guardado = !!c?.temSegredo;

async function salvar() {
    const corpo = { nome: f.nome, urlBase: f.urlBase, autenticacao: f.autenticacao };
    if (f.autenticacao === 'CABECALHO') {
        Object.assign(corpo, { cabecalho: f.cabecalho, segredo: f.chave || null });
    } else if (f.autenticacao === 'LOGIN') {
        const trocou = f.usuario || f.senha;
        if (trocou && !(f.usuario && f.senha)) throw new Error('Informe o usuário e a senha.');
        Object.assign(corpo, {
            cabecalho: 'Authorization', loginCaminho: f.loginCaminho, loginCampo: f.loginCampo,
            segredo: trocou ? JSON.stringify({ [f.campoUsuario || 'usuario']: f.usuario, [f.campoSenha || 'senha']: f.senha }) : null,
        });
    }
    const salva = c ? await api.put('/api/conexoes/' + c.id, corpo) : await api.post('/api/conexoes', corpo);
    aviso('Conexão salva.');
    fechar(salva);
}
</script>

<template>
    <Modal>
        <h2>{{ c ? 'Editar conexão' : 'Nova conexão' }}</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="cx-nome">Nome</label><input id="cx-nome" v-model="f.nome" name="nome" maxlength="80" required placeholder="Ex.: CRM antigo, ERP">
            </div>
            <div class="campo"><label for="cx-url">Endereço do sistema</label><input id="cx-url" v-model="f.urlBase" name="urlBase" type="url" maxlength="500" required placeholder="https://crm.suaempresa.com.br">
                <div class="dica">Só o começo do endereço. O caminho de cada lista (ex.: /api/leads) você informa depois, na busca.</div></div>
            <div class="campo"><label for="cx-aut">Como o Vantia entra</label>
                <select id="cx-aut" v-model="f.autenticacao" name="autenticacao">
                    <option value="CABECALHO">Com uma chave de API (cabeçalho)</option>
                    <option value="LOGIN">Com usuário e senha (login)</option>
                    <option value="NENHUMA">Sem autenticação</option>
                </select></div>

            <div v-if="f.autenticacao === 'CABECALHO'" class="grade-2 compacta">
                <div class="campo"><label for="cx-cab">Nome do cabeçalho</label><input id="cx-cab" v-model="f.cabecalho" name="cabecalho" maxlength="80" required list="cx-cabs">
                    <datalist id="cx-cabs"><option>X-Api-Key</option><option>Authorization</option></datalist></div>
                <div class="campo"><label for="cx-chave">Chave</label><input id="cx-chave" v-model="f.chave" name="chave" type="password" autocomplete="off" :required="!guardado" :placeholder="guardado ? 'guardada (em branco = manter)' : ''">
                    <div class="dica">Em "Authorization", escreva como o sistema pede (ex.: Bearer abc123).</div></div>
            </div>

            <template v-if="f.autenticacao === 'LOGIN'">
                <div class="grade-2 compacta">
                    <div class="campo"><label for="cx-lc">Endereço de login</label><input id="cx-lc" v-model="f.loginCaminho" name="loginCaminho" maxlength="300" required></div>
                    <div class="campo"><label for="cx-lf">Campo do token na resposta</label><input id="cx-lf" v-model="f.loginCampo" name="loginCampo" maxlength="120">
                        <div class="dica">Se o sistema guarda a sessão em cookie, pode deixar como está.</div></div>
                </div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="cx-us">Usuário</label><input id="cx-us" v-model="f.usuario" name="usuarioDoSistema" autocomplete="off" :required="!guardado" :placeholder="guardado ? 'guardado (em branco = manter)' : ''"></div>
                    <div class="campo"><label for="cx-se">Senha</label><input id="cx-se" v-model="f.senha" name="senhaDoSistema" type="password" autocomplete="new-password" :required="!guardado"></div>
                </div>
                <details class="cx-avancado">
                    <summary>Nomes dos campos no login</summary>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="cx-cu">Campo do usuário</label><input id="cx-cu" v-model="f.campoUsuario" maxlength="40"></div>
                        <div class="campo"><label for="cx-cs">Campo da senha</label><input id="cx-cs" v-model="f.campoSenha" maxlength="40"></div>
                    </div>
                    <div class="dica">É como o sistema espera receber: {"{{ f.campoUsuario || 'usuario' }}": "...", "{{ f.campoSenha || 'senha' }}": "..."}. Se mudar aqui, digite o usuário e a senha de novo.</div>
                </details>
                <p class="suave pequeno">Use um usuário criado só para a integração, com o acesso mínimo necessário. O usuário e a senha ficam cifrados e não aparecem mais na tela.</p>
            </template>

            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>

<style scoped>
.cx-avancado { margin: 0 0 12px; }
.cx-avancado summary { cursor: pointer; color: var(--texto-suave); font-size: 13px; margin-bottom: 8px; }
</style>
