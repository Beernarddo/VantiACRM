// Modais abertos por código, esperando o resultado — o par do antigo `modal()` + `new Promise(resolve => ...)`.
//
//   import { abrirModal, confirmar, useModal } from '@/util/modais.js';
//
//   const salvo = await abrirModal(FormOrganizacao, { org });          // resultado, ou null se cancelou
//   if (await confirmar('Excluir', 'Tem certeza?', 'Excluir', true)) { ... }
//
// O componente aberto desenha um <Modal> (componentes/Modal.vue) e fecha chamando `fechar(resultado)`:
//
//   const { fechar } = useModal();
//   ... await api.put(...); fechar(salvo);        // quem chamou abrirModal recebe `salvo`
//
// Esc, clique fora e o botão Cancelar (`@click="fechar()"`) devolvem null (ou o `cancelado` do <Modal>).
// O componente pode usar `await` no topo do <script setup>: o modal só aparece quando os dados chegaram.
// Ele enxerga o mesmo que uma tela: Pinia, Vue Router e `inject('app')`.
import { Suspense, h, inject, onErrorCaptured, provide, render } from 'vue';
import { aviso } from './aviso.js';
import { CHAVE_MODAL } from './modal-chave.js';
import Confirmar from '../componentes/Confirmar.vue';

/** O contexto do app Vue montado na página e o `app` que o App.vue oferece às telas. */
function contexto() {
    const raiz = document.querySelector('[data-v-app]');   // o Vue marca assim o elemento onde montou (#raiz)
    const appVue = raiz?.__vue_app__;
    if (!appVue) throw new Error('abrirModal: o app ainda não foi montado.');
    // provide('app', ...) é feito pelo componente raiz (App.vue), não pelo app: pega de lá.
    return { appContext: appVue._context, app: raiz._vnode?.component?.provides?.app };
}

/**
 * Abre `Componente` como modal e devolve uma Promise com o que ele passar a `fechar(resultado)`.
 * Se fechar sem resultado (Cancelar, Esc, clique fora), devolve null.
 * Se o componente falhar ao abrir (ex.: a API recusou), mostra o aviso de erro e devolve null.
 */
export function abrirModal(Componente, props = {}) {
    const { appContext, app } = contexto();
    return new Promise(resolve => {
        const caixa = document.createElement('div');   // fica fora da página: o <Modal> se leva ao <body> (Teleport)
        let aberto = true;
        let desenhou = false;
        const fechar = (resultado = null) => {
            if (!aberto) return;
            aberto = false;
            render(null, caixa);
            resolve(resultado ?? null);
        };
        const Hospedeiro = {
            name: 'ModalAberto',
            setup() {
                if (app) provide('app', app);
                provide(CHAVE_MODAL, { fechar, desenhou: () => { desenhou = true; } });
                onErrorCaptured(e => {
                    if (desenhou) return true;   // erro com o modal já na tela: segue o caminho normal (console)
                    console.error(e);
                    aviso(e?.message || 'Algo deu errado. Tente de novo.', 'erro');
                    fechar(null);
                    return false;
                });
                return () => h(Suspense, null, { default: () => h(Componente, props) });
            },
        };
        const vnode = h(Hospedeiro);
        vnode.appContext = appContext;
        render(vnode, caixa);
    });
}

/**
 * Para o componente aberto por abrirModal: `const { fechar } = useModal()`.
 * Num <Modal> usado direto no template de uma tela (fora de abrirModal), `fechar` não faz nada:
 * ali quem fecha é a tela, pelo evento @fechar do <Modal>.
 */
export function useModal() {
    const m = inject(CHAVE_MODAL, null);
    return { fechar: m ? m.fechar : () => { }, programatico: !!m };
}

/** Confirmação simples. Devolve true só se a pessoa clicou no botão de confirmar. */
export async function confirmar(titulo, texto, botao = 'Confirmar', perigo = false) {
    return (await abrirModal(Confirmar, { titulo, texto, botao, perigo })) === true;
}
