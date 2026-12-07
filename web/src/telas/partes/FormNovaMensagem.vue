<!-- Modal "Nova conversa no WhatsApp" / "Novo e-mail" da tela Conversas (o antigo novaMensagem de telas/conversas.js).

         abrirModal(FormNovaMensagem, { canal: 'WHATSAPP' })     // ou 'EMAIL'

     Ao enviar, já leva para a conversa (#/conversas/WHATSAPP/{numero} ou #/conversas/email/{e-mail}). -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';
import CampoBusca from '@/componentes/CampoBusca.vue';

const props = defineProps({ canal: { type: String, required: true } });
const app = inject('app');
const { fechar } = useModal();

const zap = props.canal === 'WHATSAPP';
const contato = ref(null);
const f = reactive({ para: '', modeloMeta: '', assunto: '', texto: '' });

async function enviar() {
    const m = await api.post('/api/mensagens', {
        canal: props.canal, contatoId: contato.value ? Number(contato.value.id) : null, para: f.para || null,
        assunto: zap ? undefined : f.assunto, texto: f.texto, modeloMeta: zap ? f.modeloMeta || null : null,
    });
    fechar();
    if (m.status === 'FALHOU') aviso(m.erro || 'A mensagem não foi enviada.', 'erro'); else aviso('Mensagem enviada.');
    app.ir('conversas/' + (zap ? 'WHATSAPP' : 'email') + '/' + encodeURIComponent(m.numero));
}
</script>

<template>
    <Modal>
        <h2>{{ zap ? 'Nova conversa no WhatsApp' : 'Novo e-mail' }}</h2>
        <Formulario :acao="enviar" v-slot="{ enviando }">
            <CampoBusca v-model="contato" nome="contatoId" tipo="contatos" rotulo="Contato (opcional)"
                        :dica="'Escolha um contato ou digite ' + (zap ? 'o número' : 'o e-mail') + ' abaixo.'" />
            <div class="campo"><label for="nm-para">{{ zap ? 'Telefone' : 'E-mail' }}</label><input id="nm-para" v-model="f.para" name="para" :placeholder="zap ? '(11) 98888-7777' : 'nome@empresa.com'"></div>
            <div v-if="zap" class="campo"><label for="nm-modelo">Modelo aprovado na Meta (para iniciar conversa)</label><input id="nm-modelo" v-model="f.modeloMeta" name="modeloMeta" placeholder="ex.: boas_vindas"></div>
            <div v-else class="campo"><label for="nm-assunto">Assunto</label><input id="nm-assunto" v-model="f.assunto" name="assunto" maxlength="200"></div>
            <div class="campo"><label for="nm-texto">Mensagem</label><textarea id="nm-texto" v-model="f.texto" name="texto" rows="5" maxlength="4000"></textarea></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Enviar</button>
            </div>
        </Formulario>
    </Modal>
</template>
