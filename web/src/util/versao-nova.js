// Versão nova publicada com o app aberto: as telas carregam sob demanda e os arquivos da versão anterior
// deixam de existir ("Failed to fetch dynamically imported module"). Em vez de mostrar o erro, recarrega
// a página uma vez para pegar a versão nova. A marca na sessão evita recarregar em laço se o erro for outro
// (servidor fora do ar, por exemplo): só tenta de novo depois de 30 segundos.
const MARCA = 'vantia.recarregouVersao';
const PADRAO = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS/i;

export function recarregarSeVersaoNova(erro) {
    const msg = String(erro?.message || erro?.reason?.message || erro || '');
    if (!PADRAO.test(msg)) return false;
    const antes = Number(sessionStorage.getItem(MARCA) || 0);
    if (Date.now() - antes < 30000) return false;   // já recarregou agora há pouco: deixa o erro aparecer
    sessionStorage.setItem(MARCA, String(Date.now()));
    location.reload();
    return true;
}

window.addEventListener('vite:preloadError', ev => { if (recarregarSeVersaoNova(ev.payload)) ev.preventDefault(); });
window.addEventListener('unhandledrejection', ev => { if (recarregarSeVersaoNova(ev.reason)) ev.preventDefault(); });
