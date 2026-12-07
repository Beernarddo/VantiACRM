// Tempo real nas listas (Visão Geral e CRM > Leads/Oportunidades): quando outra pessoa cria ou muda algo,
// a lista é buscada de novo depois de um pequeno atraso (vários eventos seguidos viram uma busca só).
//
//   recarregarAoVivo('lead.*', carregar);      // no topo do <script setup>, ANTES do primeiro await
//
// Para de ouvir sozinho quando a tela sai (onUnmounted). Falha na busca silenciosa é ignorada: a lista fica como estava.
import { onUnmounted } from 'vue';
import { aoEvento } from '@/tempo-real.js';

export function recarregarAoVivo(padrao, recarregar, atraso = 1500) {
    let relogio;
    const parar = aoEvento(padrao, () => {
        clearTimeout(relogio);
        relogio = setTimeout(() => { Promise.resolve().then(recarregar).catch(() => { }); }, atraso);
    });
    onUnmounted(() => { clearTimeout(relogio); parar(); });
}
