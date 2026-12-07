<!-- "Enviar mensagem" com modelo (o antigo enviarMensagem): monta o texto com as variáveis e envia pelo Vantia
     (canal ligado em Configurações) ou abre o WhatsApp (wa.me) / o e-mail (mailto) do aparelho, registrando o
     contato no histórico do cliente. Abra com `enviarMensagem({ canal, destino, contato, org })` de
     util/formularios.js. Devolve true quando a mensagem foi enviada/aberta, false se cancelou.

     Props: canal 'WHATSAPP' | 'EMAIL'; destino (telefone ou e-mail); contato { id, nome }; org { id, nome }. -->
<script setup>
import { reactive } from 'vue';
import { api } from '../api.js';
import { useSessao } from '../lojas/sessao.js';
import { aviso } from '../util/aviso.js';
import { useModal } from '../util/modais.js';
import { modelos } from '../util/dados.js';
import { preencher } from '../util/mensagem.js';
import { linkWhats } from '../util/formato.js';
import Modal from './Modal.vue';
import Formulario from './Formulario.vue';

const props = defineProps({
    canal: { type: String, required: true },
    destino: { type: String, required: true },
    contato: { type: Object, default: null },
    org: { type: Object, default: null },
});
const { fechar } = useModal();
const sessao = useSessao();
const { canal, destino, contato, org } = props;

const [todos, estado] = await Promise.all([modelos().catch(() => []), api.get('/api/mensagens/estado').catch(() => ({}))]);
const lista = todos.filter(m => m.canal === canal);
// Canal ligado em Configurações: a mensagem sai pelo Vantia e fica em Conversas. Senão, abre o app do aparelho.
const peloVantia = canal === 'WHATSAPP' ? !!estado.whatsapp : !!estado.email;
const vars = { nome: contato?.nome, empresa: org?.nome, vendedor: sessao.usuario.nome, minhaEmpresa: sessao.empresa.nome };
const whats = canal === 'WHATSAPP';

const f = reactive({ modeloId: '', assunto: '', texto: '', registrar: !!org });

function trocouModelo(ev) {
    f.modeloId = ev.target.value;
    const m = lista.find(x => String(x.id) === String(f.modeloId));
    f.texto = m ? preencher(m.corpo, vars) : '';
    if (!whats) f.assunto = m ? preencher(m.assunto, vars) : '';
}

async function enviar() {
    const texto = (f.texto || '').trim();
    const assunto = whats ? undefined : f.assunto;
    const registrar = f.registrar && !!org;
    if (!texto) throw new Error('Escreva a mensagem ou escolha um modelo.');
    if (peloVantia) {
        const m = await api.post('/api/mensagens', {
            canal, para: destino, contatoId: contato?.id || null, organizacaoId: org?.id || null, assunto, texto,
        });
        if (m.status === 'FALHOU') throw new Error(m.erro || 'A mensagem não foi enviada.');
        if (registrar) {
            await api.post(`/api/organizacoes/${org.id}/relacionamentos`, {
                tipo: whats ? 'WhatsApp' : 'E-mail', contatoId: contato?.id || null,
                descricao: ((whats ? '' : (assunto ? 'Assunto: ' + assunto + '\n' : '')) + texto).slice(0, 2000),
            });
        }
        aviso(m.status === 'SIMULADA' ? 'Mensagem registrada (o servidor de e-mail ainda não está configurado).' : 'Mensagem enviada. A conversa fica em Conversas.');
        return fechar(true);
    }
    // Abre já (antes do await) para o navegador não bloquear a nova aba.
    const url = whats ? linkWhats(destino) + '?text=' + encodeURIComponent(texto)
        : `mailto:${destino}?subject=${encodeURIComponent(assunto || '')}&body=${encodeURIComponent(texto)}`;
    if (whats) window.open(url, '_blank', 'noopener'); else location.href = url;
    if (registrar) {
        const modelo = lista.find(x => String(x.id) === String(f.modeloId));
        const desc = (modelo ? `[${modelo.nome}] ` : '') + (whats ? '' : (assunto ? 'Assunto: ' + assunto + '\n' : '')) + texto;
        await api.post(`/api/organizacoes/${org.id}/relacionamentos`, {
            tipo: whats ? 'WhatsApp' : 'E-mail', descricao: desc.slice(0, 2000), contatoId: contato?.id || null,
        });
    }
    aviso(registrar ? 'Mensagem aberta e registrada no histórico.' : 'Mensagem aberta.');
    fechar(true);
}
</script>

<template>
    <Modal :cancelado="false">
        <h2>{{ whats ? 'WhatsApp' : 'E-mail' }} para {{ contato?.nome || destino }}</h2>
        <p class="suave">{{ destino }}{{ org ? ' · ' + org.nome : '' }}</p>
        <Formulario :acao="enviar" v-slot="{ enviando }">
            <div class="campo"><label for="msg-modelo">Modelo</label>
                <select id="msg-modelo" v-model="f.modeloId" @change="trocouModelo"><option value="">Mensagem livre</option>
                    <option v-for="m in lista" :key="m.id" :value="String(m.id)">{{ m.nome }}</option></select>
                <div v-if="!lista.length" class="dica">Crie modelos em Configurações › Modelos de mensagem.</div></div>
            <div v-if="!whats" class="campo"><label for="msg-assunto">Assunto</label><input id="msg-assunto" v-model="f.assunto" name="assunto" maxlength="160"></div>
            <div class="campo"><label for="msg-texto">Mensagem</label><textarea id="msg-texto" v-model="f.texto" name="texto" rows="7" maxlength="1900"></textarea></div>
            <label class="tipo" style="margin-bottom:12px"><input v-model="f.registrar" type="checkbox" name="registrar" :disabled="!org">
                <span>Registrar no relacionamento do cliente</span></label>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar(false)">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">{{ peloVantia ? 'Enviar' : whats ? 'Abrir no WhatsApp' : 'Abrir no e-mail' }}</button>
            </div>
        </Formulario>
    </Modal>
</template>
