<!-- Equipe (#/equipe, admin e gestor): os usuários da conta. Só o administrador cria, edita, gera senha
     provisória e desliga a verificação em duas etapas de alguém. (de telas/usuarios.js) -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '../api.js';
import { useSessao } from '../lojas/sessao.js';
import { aviso } from '../util/aviso.js';
import { esquecerEquipe } from '../util/dados.js';
import { dataHora, NOME_PAPEL } from '../util/formato.js';
import { confirmar } from '../util/modais.js';
import { useEnvio } from '../util/envio.js';
import Modal from '../componentes/Modal.vue';
import Formulario from '../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const admin = sessao.admin;
const meuId = sessao.usuario.id;
const maxUsuarios = sessao.empresa.maxUsuarios;
const lista = ref(await api.get('/api/usuarios'));

async function recarregar() {
    esquecerEquipe();
    lista.value = await api.get('/api/usuarios');
}

const nomeGestor = u => lista.value.find(g => g.id === u.gestorId)?.nome || '—';

/** Modal aberto: { tipo: 'novo' | 'editar' | 'redefinir' | 'senha', ... } ou null. */
const aberto = ref(null);
const fechar = () => { aberto.value = null; };

// ---------- novo usuário ----------
const novo = reactive({ nome: '', email: '', papel: 'VENDEDOR' });
function abrirNovo() {
    Object.assign(novo, { nome: '', email: '', papel: 'VENDEDOR' });
    aberto.value = { tipo: 'novo' };
}
async function criar() {
    const r = await api.post('/api/usuarios', { nome: novo.nome, email: novo.email, papel: novo.papel });
    mostrarSenha(r.usuario, r.senhaProvisoria, 'Usuário criado');
    recarregar();
}

// ---------- editar ----------
const ed = reactive({ nome: '', papel: '', gestorId: 0, ativo: 'true' });
function abrirEditar(u) {
    // "Sem time" é 0; um gestor que saiu da lista (desativado) também cai em "Sem time", como na tela antiga.
    const gestores = lista.value.filter(g => g.papel === 'GESTOR' && g.ativo && g.id !== u.id);
    Object.assign(ed, {
        nome: u.nome, papel: u.papel, ativo: u.ativo ? 'true' : 'false',
        gestorId: gestores.some(g => g.id === u.gestorId) ? u.gestorId : 0,
    });
    aberto.value = { tipo: 'editar', u, souEu: u.id === meuId, comTime: u.papel !== 'ADMIN', gestores };
}
async function salvarEdicao() {
    const { u, souEu, comTime } = aberto.value;
    const corpo = { nome: ed.nome, papel: ed.papel };
    if (comTime) corpo.gestorId = Number(ed.gestorId);
    if (!souEu) corpo.ativo = ed.ativo === 'true';
    await api.put('/api/usuarios/' + u.id, corpo);
    fechar();
    aviso('Usuário atualizado.');
    if (souEu) await app.recarregarEu(); else recarregar();
}

// ---------- gerar nova senha ----------
const { enviando: gerando, erro: erroGerar, enviar: enviarGerar } = useEnvio();
function abrirRedefinir(u) {
    erroGerar.value = '';
    aberto.value = { tipo: 'redefinir', u };
}
const gerarSenha = () => enviarGerar(async () => {
    const u = aberto.value.u;
    const r = await api.post(`/api/usuarios/${u.id}/redefinir-senha`);
    mostrarSenha(u, r.senhaProvisoria, 'Nova senha gerada');
    recarregar();
});

// ---------- senha provisória (aparece uma vez só) ----------
function mostrarSenha(u, senha, titulo) {
    aberto.value = { tipo: 'senha', u, senha, titulo };
}
async function copiarSenha() {
    const { u, senha } = aberto.value;
    const texto = `Acesso ao Vantia CRM\nEndereço: ${location.origin}\nE-mail: ${u.email}\nSenha provisória: ${senha}`;
    try { await navigator.clipboard.writeText(texto); aviso('Copiado.'); }
    catch { aviso('Não deu para copiar. Selecione a senha e copie.', 'erro'); }
}

// ---------- desligar a verificação em duas etapas de alguém ----------
async function desligar2fa(u) {
    if (!await confirmar('Desligar a verificação de ' + u.nome + '?', 'Use quando a pessoa perdeu o celular e os códigos de recuperação. Ela entra só com a senha e pode ligar de novo em Meu perfil.', 'Desligar')) return;
    try {
        await api.del('/api/usuarios/' + u.id + '/2fa');
        aviso('Verificação desligada para ' + u.nome + '.');
        recarregar();
    } catch (e) {
        aviso(e.message, 'erro');
    }
}
</script>

<template>
    <div class="cabecalho">
        <div>
            <h1>Equipe</h1>
            <p class="suave">{{ lista.filter(u => u.ativo).length }} ativo(s) de {{ lista.length }}{{ maxUsuarios
                ? ` · seu plano permite até ${maxUsuarios} ativos` : '' }}</p>
        </div>
        <button v-if="admin" class="botao" type="button" data-novo @click="abrirNovo">Novo usuário</button>
    </div>
    <div class="cartao" style="padding:8px 12px">
        <div class="tabela-rolagem">
            <table>
                <thead><tr>
                    <th>Nome</th><th class="opcional">E-mail</th><th>Papel</th><th class="opcional">Time</th><th>Situação</th>
                    <th class="opcional">Último acesso</th><th v-if="admin"><span class="suave" style="position:absolute;left:-9999px">Ações</span></th>
                </tr></thead>
                <tbody>
                    <tr v-for="u in lista" :key="u.id">
                        <td><strong>{{ u.nome }}</strong> <span v-if="u.id === meuId" class="suave pequeno">(você)</span></td>
                        <td class="opcional">{{ u.email }}</td>
                        <td>{{ NOME_PAPEL[u.papel] }}</td>
                        <td class="opcional"><template v-if="u.gestorId">{{ nomeGestor(u) }}</template><span v-else class="suave">—</span></td>
                        <td><span v-if="!u.ativo" class="selo cinza">Desativado</span>
                            <span v-else-if="u.trocarSenha" class="selo ambar">Primeiro acesso pendente</span>
                            <span v-else class="selo verde">Ativo</span> <span v-if="u.doisFatores" class="selo" title="Verificação em duas etapas ligada">2 etapas</span></td>
                        <td class="opcional">{{ dataHora(u.ultimoAcesso) }}</td>
                        <td v-if="admin"><div class="acoes">
                            <button class="botao secundario mini" type="button" @click="abrirEditar(u)">Editar</button>
                            <button v-if="u.id !== meuId" class="botao secundario mini" type="button" @click="abrirRedefinir(u)">Nova senha</button>
                            <button v-if="u.doisFatores && u.id !== meuId" class="botao secundario mini" type="button" title="Para quem perdeu o celular" @click="desligar2fa(u)">Desligar 2 etapas</button>
                        </div></td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>

    <Modal v-if="aberto?.tipo === 'novo'" @fechar="fechar">
        <h2>Novo usuário</h2>
        <Formulario :acao="criar" v-slot="{ enviando }">
            <div class="campo"><label for="n-nome">Nome</label><input id="n-nome" v-model="novo.nome" name="nome" maxlength="120" required></div>
            <div class="campo"><label for="n-email">E-mail</label><input id="n-email" v-model="novo.email" name="email" type="email" maxlength="160" required></div>
            <div class="campo"><label for="n-papel">Papel</label>
                <select id="n-papel" v-model="novo.papel" name="papel">
                    <option v-for="(n, v) in NOME_PAPEL" :key="v" :value="v">{{ n }}</option>
                </select>
                <div class="dica">Administrador: tudo, inclusive usuários e empresa. Gestor: acompanha a equipe toda.
                    Vendedor: trabalha a própria carteira.</div></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Criar usuário</button>
            </div>
        </Formulario>
    </Modal>

    <Modal v-else-if="aberto?.tipo === 'editar'" @fechar="fechar">
        <h2>Editar usuário</h2>
        <p class="suave">{{ aberto.u.email }}</p>
        <Formulario :acao="salvarEdicao" v-slot="{ enviando }">
            <div class="campo"><label for="e-nome">Nome</label><input id="e-nome" v-model="ed.nome" name="nome" maxlength="120" required></div>
            <div class="campo"><label for="e-papel">Papel</label>
                <select id="e-papel" v-model="ed.papel" name="papel">
                    <option v-for="(n, v) in NOME_PAPEL" :key="v" :value="v">{{ n }}</option>
                </select>
                <div class="dica">Administrador: tudo, inclusive usuários e empresa. Gestor: acompanha a equipe toda.
                    Vendedor: trabalha a própria carteira.</div></div>
            <div v-if="aberto.comTime" class="campo"><label for="e-gestor">Time (gestor)</label>
                <select id="e-gestor" v-model="ed.gestorId" name="gestorId"><option :value="0">Sem time</option>
                    <option v-for="g in aberto.gestores" :key="g.id" :value="g.id">{{ g.nome }}</option>
                </select><div class="dica">O gestor passa a ver só as pessoas do time dele. Gestor sem ninguém no time vê todos.</div></div>
            <div v-if="!aberto.souEu" class="campo"><label for="e-ativo">Acesso</label>
                <select id="e-ativo" v-model="ed.ativo" name="ativo">
                    <option value="true">Ativo</option>
                    <option value="false">Desativado (não entra mais no sistema)</option>
                </select>
            </div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>

    <Modal v-else-if="aberto?.tipo === 'redefinir'" @fechar="fechar">
        <h2>Gerar nova senha</h2>
        <p>{{ aberto.u.nome }} vai receber uma senha provisória e terá de criar uma nova no próximo acesso. A senha atual deixa de funcionar.</p>
        <div class="erro-form" role="alert">{{ erroGerar }}</div>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="fechar">Cancelar</button>
            <button class="botao" type="button" :disabled="gerando" @click="gerarSenha">Gerar senha</button>
        </div>
    </Modal>

    <Modal v-else-if="aberto?.tipo === 'senha'" @fechar="fechar">
        <h2>{{ aberto.titulo }}</h2>
        <p>Passe estes dados para <strong>{{ aberto.u.nome }}</strong>. A senha aparece só agora.</p>
        <div class="pequeno suave">E-mail</div>
        <div style="margin-bottom:8px"><strong>{{ aberto.u.email }}</strong></div>
        <div class="pequeno suave">Senha provisória</div>
        <div class="senha-mostrada">{{ aberto.senha }}</div>
        <p class="pequeno suave">No primeiro acesso, o sistema pede para criar uma senha nova.</p>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="copiarSenha">Copiar</button>
            <button class="botao" type="button" @click="fechar">Pronto</button>
        </div>
    </Modal>
</template>
