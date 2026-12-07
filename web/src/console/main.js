// Entrada do Console Vantia (servido em /console): só a equipe da Vantia. É um app separado do CRM, com login
// próprio, token próprio (console/api.js) e casca própria. Os endereços são por #/... e, como são só cinco telas
// fixas, quem lê o endereço é o próprio App.vue (sem Vue Router nem Pinia).
import { createApp } from 'vue';
import '../estilos/app.css';
import '../estilos/celular.css';
import App from './App.vue';
import '../util/celular.js';

createApp(App).mount('#raiz');
