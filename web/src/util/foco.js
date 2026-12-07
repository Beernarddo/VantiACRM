// Diretiva v-foco: leva o foco ao campo quando ele aparece (o antigo `el.querySelector('#x').focus()`).
//
//   import { vFoco } from '@/util/foco.js';        // em <script setup>, o nome vFoco já vira v-foco
//   <input id="email" v-model="f.email" v-foco>
//
// v-foco="false" desliga. Num modal, o foco só é aplicado depois do <Modal> focar o primeiro campo.
export const vFoco = {
    mounted(el, { value }) {
        if (value === false) return;
        // Espera um instante: dentro de um <Modal>, o mounted dele (que foca o primeiro campo) roda depois.
        queueMicrotask(() => { if (el.isConnected) el.focus(); });
    },
};
