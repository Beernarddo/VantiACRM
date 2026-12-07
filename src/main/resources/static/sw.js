// Service worker do Vantia CRM: deixa instalar como app, mostra uma tela simples sem internet
// e recebe os avisos (Web Push) mesmo com o app fechado. Os dados nunca ficam guardados aqui.
const VERSAO = 'vantia-v1';
const OFFLINE = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sem conexão · Vantia CRM</title><body style="margin:0;font-family:system-ui,sans-serif;background:#0B1F3A;color:#fff;display:grid;place-items:center;min-height:100vh;text-align:center;padding:24px">
<div><h1 style="font-size:22px">Sem conexão com a internet</h1><p style="color:#A7ADB8">O Vantia volta assim que a conexão voltar.</p>
<button onclick="location.reload()" style="font:inherit;padding:10px 18px;border-radius:8px;border:0;background:#00D4FF;color:#0B1F3A;font-weight:600">Tentar de novo</button></div></body></html>`;

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

// Só a navegação passa por aqui: sem internet, mostra a página de aviso. API e arquivos vão direto à rede.
self.addEventListener('fetch', e => {
    if (e.request.mode !== 'navigate') return;
    e.respondWith(fetch(e.request).catch(() => new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } })));
});

self.addEventListener('push', e => {
    let d = {};
    try { d = e.data ? e.data.json() : {}; } catch { d = { corpo: e.data ? e.data.text() : '' }; }
    e.waitUntil(self.registration.showNotification(d.titulo || 'Vantia CRM', {
        body: d.corpo || '',
        icon: '/img/icone-192.png',
        badge: '/img/badge-96.png',
        tag: d.tag || undefined,
        renotify: !!d.tag,
        data: { link: d.link || '#/visao-geral' },
    }));
});

self.addEventListener('notificationclick', e => {
    e.notification.close();
    const destino = new URL('/' + (e.notification.data?.link || '#/visao-geral'), self.location.origin).href;
    e.waitUntil((async () => {
        const abertas = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
        for (const c of abertas) {
            if (new URL(c.url).origin === self.location.origin) {
                await c.focus();
                try { await c.navigate(destino); } catch { c.postMessage({ ir: e.notification.data?.link }); }
                return;
            }
        }
        await self.clients.openWindow(destino);
    })());
});
