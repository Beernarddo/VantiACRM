// Entrada do CRM: Vue 3 + Pinia (estado) + Vue Router (endereços #/...).
import { createApp } from 'vue';
import { createPinia } from 'pinia';
import './estilos/app.css';
import './estilos/celular.css';
import App from './App.vue';
import { roteador } from './rotas.js';
import './util/celular.js';
import './util/dicas.js';   // descrição ao passar o mouse em todo o app
import './util/versao-nova.js';   // versão nova publicada com o app aberto: recarrega sozinho

createApp(App).use(createPinia()).use(roteador).mount('#raiz');

// App instalável e avisos (service worker). Sem ele o app funciona igual, só sem avisos no celular.
if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/sw.js').catch(() => { });
    // Clique num aviso com o app aberto: vai para a tela do aviso.
    navigator.serviceWorker.addEventListener('message', e => { if (e.data?.ir) location.hash = e.data.ir; });
}
