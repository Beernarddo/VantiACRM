<!-- Equipe Vantia (#/equipe): quem entra no Console. Criar pessoa (senha provisória), desativar/reativar e
     refazer a verificação em duas etapas de quem perdeu o celular e gerar senha provisória para quem esqueceu a senha.
     Tudo fica na Auditoria do Console, e refazer/gerar senha encerra as sessões da pessoa. Os administradores da
     plataforma (VANTIA_PLATAFORMA_ADMINS) só têm o acesso mexido por eles mesmos ou pelo comando do servidor. -->
<script setup>
import { ref } from 'vue';
import { get, post, put } from '../api.js';
import { estado } from '../estado.js';
import { aviso } from '../../util/aviso.js';
import { dataHora } from '../../util/formato.js';
import { abrirModal, confirmar } from '../../util/modais.js';
import FormOperador from '../partes/FormOperador.vue';
import MostrarSenha from '../partes/MostrarSenha.vue';

const lista = ref(await get('/operadores'));
async function recarregar() { lista.value = await get('/operadores'); }

async function nova() {
    const r = await abrirModal(FormOperador);
    if (!r) return;
    await recarregar();
    abrirModal(MostrarSenha, { titulo: 'Acesso ao Console criado', nome: r.nome, email: r.email, senha: r.senhaProvisoria, endereco: location.origin + '/console' });
}

async function ativar(o) {
    try { await put(`/operadores/${o.id}/ativo`, { ativo: !o.ativo }); } catch (e) { aviso(e.message, 'erro'); return; }
    await recarregar();
}

async function zerar(o) {
    if (!await confirmar('Refazer a verificação?', 'No próximo login (com a verificação ligada) a pessoa lê um QR code novo no app autenticador.', 'Refazer')) return;
    try { await post(`/operadores/${o.id}/zerar-2fa`); } catch (e) { aviso(e.message, 'erro'); return; }
    await recarregar();
    aviso('Pronto: as sessões dela foram encerradas e no próximo login ela configura de novo.');
}

async function novaSenha(o) {
    if (!await confirmar('Gerar senha provisória?', 'A senha atual deixa de valer, as sessões abertas da pessoa são encerradas e ela cria uma senha nova no próximo acesso.', 'Gerar')) return;
    let r;
    try { r = await post(`/operadores/${o.id}/redefinir-senha`); } catch (e) { aviso(e.message, 'erro'); return; }
    await recarregar();
    abrirModal(MostrarSenha, { titulo: 'Senha provisória gerada', nome: o.nome, email: o.email, senha: r.senhaProvisoria, endereco: location.origin + '/console' });
}
</script>

<template>
    <div class="cabecalho">
        <div><h1>Equipe Vantia</h1><p class="suave">Quem entra no Console.</p></div>
        <button class="botao" type="button" @click="nova">Nova pessoa</button>
    </div>
    <div class="cartao">
        <div class="tabela-rolagem">
            <table class="tabela-dados">
                <thead><tr><th>Nome</th><th>E-mail</th><th>Situação</th><th>Último acesso</th><th></th></tr></thead>
                <tbody>
                    <tr v-for="o in lista" :key="o.id">
                        <td><strong>{{ o.nome }}</strong><template v-if="o.id === estado.eu.id">{{ ' ' }}<span class="suave pequeno">(você)</span></template></td>
                        <td>{{ o.email }}</td>
                        <td>
                            <span v-if="!o.ativo" class="selo cinza">Desativado</span><span v-else class="selo verde">Ativo</span>
                            <template v-if="o.doisFatores">{{ ' ' }}<span class="selo">2 etapas</span></template>
                        </td>
                        <td><template v-if="o.ultimoAcesso">{{ dataHora(o.ultimoAcesso) }}</template><span v-else class="suave">nunca</span></td>
                        <td>
                            <div class="acoes">
                                <template v-if="o.id !== estado.eu.id">
                                    <button class="botao secundario mini" type="button" @click="ativar(o)">{{ o.ativo ? 'Desativar' : 'Reativar' }}</button>
                                    <button v-if="o.doisFatores" class="botao secundario mini" type="button" title="Perdeu o celular" @click="zerar(o)">Refazer 2 etapas</button>
                                    <button v-if="o.ativo" class="botao secundario mini" type="button" title="Esqueceu a senha" @click="novaSenha(o)">Nova senha</button>
                                </template>
                            </div>
                        </td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>
</template>
