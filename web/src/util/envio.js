// Envio de formulário — o par do antigo `aoEnviar(form, acao)`.
//
//   const { enviando, erro, enviar } = useEnvio();
//   async function salvar() { await api.post('/api/x', { ...f }); aviso('Salvo.'); }
//
//   <form novalidate @submit.prevent="enviar(salvar)">
//       <div class="erro-form" role="alert">{{ erro }}</div>
//       ...
//       <button class="botao" type="submit" :disabled="enviando">Salvar</button>
//   </form>
//
// `enviar(acao)`: limpa o erro, marca `enviando` (o botão fica desabilitado), roda a ação e, se ela lançar,
// põe a mensagem em `erro`. Devolve true se deu certo. Enquanto uma ação roda, um segundo envio é ignorado.
// Quem só quer isso pronto usa o componente <Formulario> (componentes/Formulario.vue).
import { ref } from 'vue';
import { aviso } from './aviso.js';

/** semCaixa: true = o formulário não tem .erro-form; o erro sai como aviso no canto da tela. */
export function useEnvio({ semCaixa = false } = {}) {
    const enviando = ref(false);
    const erro = ref('');

    async function enviar(acao) {
        if (enviando.value) return false;
        erro.value = '';
        enviando.value = true;
        try {
            // Sem `await` antes de chamar: a ação começa dentro do clique (o navegador deixa abrir aba/arquivo).
            await acao();
            return true;
        } catch (e) {
            const msg = e?.message || 'Algo deu errado. Tente de novo.';
            if (semCaixa) aviso(msg, 'erro'); else erro.value = msg;
            return false;
        } finally {
            enviando.value = false;
        }
    }

    return { enviando, erro, enviar };
}
