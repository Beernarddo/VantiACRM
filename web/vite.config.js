import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { fileURLToPath, URL } from 'node:url';

// Duas páginas: o CRM (index.html) e o Console da Vantia (console.html, servido em /console).
// Em desenvolvimento (npm run dev), /api e /ws vão para a API em VANTIA_API (padrão: http://localhost:8091).
const api = process.env.VANTIA_API || 'http://localhost:8091';

export default defineConfig({
    plugins: [vue()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    build: {
        rollupOptions: {
            input: {
                crm: fileURLToPath(new URL('./index.html', import.meta.url)),
                console: fileURLToPath(new URL('./console.html', import.meta.url)),
            },
        },
    },
    server: {
        port: 5173,
        proxy: {
            '/api': { target: api, changeOrigin: true },
            '/ws': { target: api, ws: true, changeOrigin: true },
        },
    },
});
