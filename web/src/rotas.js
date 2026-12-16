// Endereços do app (#/...). Cada tela fica em src/telas/ e é carregada só quando abre.
//
// Uma tela recebe a propriedade `params` (lista): "#/oportunidade/12" -> params = ['12'].
// menu = aparece no menu (na ordem); secao = item marcado nas telas de detalhe; titulo = topo.
import { createRouter, createWebHashHistory } from 'vue-router';
import { sessao as tokens } from './api.js';
import { useSessao } from './lojas/sessao.js';
import { aviso } from './util/aviso.js';

const GESTAO = ['ADMIN', 'GESTOR'];
export const INICIAL = 'visao-geral';

export const TELAS = {
    'entrar':        { publica: true, tela: () => import('./telas/Entrar.vue') },
    'criar-conta':   { publica: true, tela: () => import('./telas/CriarConta.vue') },
    'esqueci':       { publica: true, tela: () => import('./telas/Esqueci.vue') },
    'redefinir':     { publica: true, tela: () => import('./telas/Esqueci.vue'), extra: { redefinir: true } },
    'trocar-senha':  { tela: () => import('./telas/TrocarSenha.vue'), semCasca: true },
    'crm':           { tela: () => import('./telas/Crm.vue'), menu: 'CRM', icone: 'crm', titulo: 'CRM' },
    'visao-geral':   { tela: () => import('./telas/VisaoGeral.vue'), menu: 'Visão Geral', icone: 'visao', titulo: 'Visão Geral' },
    'pipeline':      { tela: () => import('./telas/Funil.vue'), menu: 'Pipeline', icone: 'pipeline', titulo: 'Pipeline' },
    'relacionamento': { tela: () => import('./telas/Relacionamento.vue'), menu: 'Relacionamento', icone: 'relacionamento', titulo: 'Relacionamento' },
    'conversas':     { tela: () => import('./telas/Conversas.vue'), menu: 'Conversas', icone: 'conversas', titulo: 'Conversas' },
    'agenda':        { tela: () => import('./telas/Agenda.vue'), menu: 'Agenda', icone: 'agenda', titulo: 'Agenda' },
    'equipe':        { tela: () => import('./telas/Usuarios.vue'), menu: 'Equipe', icone: 'equipe', titulo: 'Equipe', papeis: GESTAO },
    'relatorios':    { tela: () => import('./telas/Relatorios.vue'), menu: 'Relatórios', icone: 'relatorios', titulo: 'Relatórios', papeis: GESTAO },
    // Sem `papeis`: o vendedor abre a análise que recebeu no chat (e vê só os dados dele).
    'bi':            { tela: () => import('./telas/Bi.vue'), secao: 'relatorios', titulo: 'BI' },
    'portfolio':     { tela: () => import('./telas/Portfolio.vue'), menu: 'Portfólio', icone: 'portfolio', titulo: 'Portfólio' },
    'configuracoes': { tela: () => import('./telas/Configuracoes.vue'), titulo: 'Configurações' },
    'proposta':      { tela: () => import('./telas/Proposta.vue'), secao: 'pipeline', titulo: 'Proposta' },
    'oportunidades': { tela: () => import('./telas/Oportunidades.vue'), secao: 'visao-geral', titulo: 'Oportunidades' },
    'oportunidade':  { tela: () => import('./telas/Oportunidade.vue'), secao: 'pipeline', titulo: 'Oportunidade' },
    'organizacao':   { tela: () => import('./telas/Organizacao.vue'), secao: 'relacionamento', titulo: 'Relacionamento · Cliente' },
    'contato':       { tela: () => import('./telas/Contato.vue'), secao: 'relacionamento', titulo: 'Relacionamento · Contato' },
};

// Endereços antigos continuam funcionando.
const ALIASES = {
    'inicio': 'visao-geral', 'funil': 'pipeline', 'atividades': 'agenda', 'organizacoes': 'relacionamento/carteira',
    'contatos': 'relacionamento/contatos', 'usuarios': 'equipe', 'empresa': 'configuracoes', 'conta': 'configuracoes/perfil',
};

const lista = p => (Array.isArray(p) ? p : p ? [p] : []);

const routes = [
    { path: '/', redirect: '/' + INICIAL },
    // Link do Console Vantia (#/suporte/{token}): sessão de suporte só nesta aba.
    { path: '/suporte/:token', name: 'suporte', component: { render: () => null } },
    ...Object.entries(ALIASES).map(([de, para]) => ({
        path: `/${de}/:p(.*)*`,
        redirect: r => '/' + para + (lista(r.params.p).length ? '/' + lista(r.params.p).join('/') : ''),
    })),
    ...Object.entries(TELAS).map(([rota, t]) => ({
        path: `/${rota}/:p(.*)*`,
        name: rota,
        component: t.tela,
        props: r => ({ params: lista(r.params.p), ...(t.extra || {}) }),
        meta: { rota, ...t },
    })),
    { path: '/:tudo(.*)*', name: 'desconhecida', component: { render: () => null } },
];

export const roteador = createRouter({ history: createWebHashHistory(), routes });

/** Módulo desligado na Personalização some do menu e não abre (rota = chave do módulo). */
export function pode(rota, s) {
    const t = TELAS[rota];
    return !!t && (!t.papeis || t.papeis.includes(s.papel)) && s.moduloLigado(rota);
}

roteador.beforeEach(async para => {
    const s = useSessao();
    if (para.name === 'suporte') {
        tokens.suporte(para.params.token);
        s.eu = null;
        return { path: '/configuracoes', replace: true };
    }
    const logado = !!tokens.token();
    if (para.name === 'desconhecida') return '/' + (logado ? INICIAL : 'entrar');
    const t = para.meta;
    if (!t?.rota) return true;
    if (!logado && !t.publica) return '/entrar';
    if (logado && t.publica) return '/' + INICIAL;
    if (logado && !s.eu) {
        try { await s.carregar(); } catch (e) {
            if (!tokens.token()) return '/entrar';   // a sessão caiu
            aviso(e.message, 'erro');
            return false;
        }
    }
    // Suporte da Vantia não troca a senha provisória do cliente (é dele).
    if (s.eu?.usuario.trocarSenha && !s.eu.suporteVantia && t.rota !== 'trocar-senha') return '/trocar-senha';
    if (s.eu && !pode(t.rota, s)) return '/' + INICIAL;
    return true;
});

roteador.afterEach(para => {
    document.title = (para.meta?.titulo ? para.meta.titulo + ' · ' : '') + 'Vantia CRM';
});

/** Vai para um endereço ("oportunidade/12"). Se já está nele, a tela é remontada (igual a recarregar). */
export const ir = rota => roteador.push('/' + String(rota).replace(/^#?\/?/, '')).catch(() => { });
