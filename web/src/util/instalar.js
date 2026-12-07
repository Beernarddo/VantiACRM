// Instalar o Vantia como app (Chrome, Edge, Android). O navegador avisa que dá para instalar e a gente
// guarda o pedido: o botão fica em Meu perfil e, no celular, aparece um aviso uma única vez.
let pedido = null;
const ouvintes = new Set();
const avisar = () => ouvintes.forEach(f => { try { f(); } catch { } });

window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); pedido = e; avisar(); });
window.addEventListener('appinstalled', () => { pedido = null; avisar(); });

export const podeInstalar = () => !!pedido;
export const jaInstalado = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
export const quandoMudar = f => { ouvintes.add(f); return () => ouvintes.delete(f); };

export async function instalar() {
    if (!pedido) return false;
    pedido.prompt();
    const r = await pedido.userChoice.catch(() => null);
    pedido = null;
    avisar();
    return r?.outcome === 'accepted';
}
