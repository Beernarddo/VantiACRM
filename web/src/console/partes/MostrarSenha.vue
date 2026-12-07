<!-- Mostra a senha provisória recém-criada (o antigo mostrarSenha()): aparece só agora, com botão de copiar.
     Abrir com abrirModal(MostrarSenha, { titulo, nome, email, senha, endereco }). -->
<script setup>
import { aviso } from '../../util/aviso.js';
import { useModal } from '../../util/modais.js';
import Modal from '../../componentes/Modal.vue';

const props = defineProps({ titulo: String, nome: String, email: String, senha: String, endereco: String });
const { fechar } = useModal();

async function copiar() {
    try {
        await navigator.clipboard.writeText(`Endereço: ${props.endereco}\nE-mail: ${props.email}\nSenha provisória: ${props.senha}`);
        aviso('Copiado.');
    } catch { }
}
</script>

<template>
    <Modal>
        <h2>{{ titulo }}</h2>
        <p>Passe estes dados para <strong>{{ nome }}</strong>. A senha aparece só agora.</p>
        <div class="pequeno suave">E-mail</div><div style="margin-bottom:8px"><strong>{{ email }}</strong></div>
        <div class="pequeno suave">Senha provisória</div><div class="senha-mostrada">{{ senha }}</div>
        <p class="pequeno suave">No primeiro acesso o sistema pede para criar uma senha nova.</p>
        <div class="botoes">
            <button class="botao secundario" type="button" @click="copiar">Copiar</button>
            <button class="botao" type="button" @click="fechar()">Pronto</button>
        </div>
    </Modal>
</template>
