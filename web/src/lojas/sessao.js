// Quem está logado, a empresa dele e o que essa empresa vê (plano + personalização).
import { defineStore } from 'pinia';
import { api, sessao as tokens } from '../api.js';

const ORIGINAIS = { produto: 'Produto', tipo: 'Tipo', mensalidade: 'Mensalidade', instalacao: 'Instalação', valor: 'Valor total' };
const TIPOS_PADRAO = ['Nova venda', 'Upgrade', 'Renovação', 'Downgrade', 'Migração', 'Outro'];
// Item do menu/tela que depende de um módulo do plano.
const DO_PLANO = { leads: 'leads', portfolio: 'propostas', relacionamento: 'relacionamento', agenda: 'agenda', relatorios: 'relatorios', bi: 'bi' };

export const useSessao = defineStore('sessao', {
    state: () => ({
        /** Resposta de /api/eu: { usuario, empresa, suporteVantia }. null = ainda não carregou ou saiu. */
        eu: null,
    }),
    getters: {
        logado: () => !!tokens.token(),
        usuario: s => s.eu?.usuario || null,
        empresa: s => s.eu?.empresa || null,
        papel: s => s.eu?.usuario?.papel || null,
        /** Administrador ou gestor. */
        gerencia: s => !!s.eu && s.eu.usuario.papel !== 'VENDEDOR',
        admin: s => s.eu?.usuario?.papel === 'ADMIN',
        personalizacao: s => s.eu?.empresa?.personalizacao || null,
        modulos: s => (s.eu?.empresa?.modulos ? new Set(s.eu.empresa.modulos) : null),
    },
    actions: {
        async carregar() {
            this.eu = await api.get('/api/eu');
            return this.eu;
        },
        /** Depois de login/cadastro: guarda o token e carrega o usuário. Devolve a sessão recebida. */
        async entrou(sessaoNova) {
            tokens.salvar(sessaoNova.token);
            await this.carregar();
            return sessaoNova;
        },
        sair() {
            tokens.sair();
            this.eu = null;
        },
        /** O plano inclui o módulo? (leads, whatsapp, lojas, previsao, automacoes, propostas, metas, integracoes) */
        temModulo(k) {
            return !this.modulos || this.modulos.has(k);
        },
        /** Item ligado: o plano inclui e a personalização não desligou (relacionamento, conversas, agenda, portfolio, leads). */
        moduloLigado(k) {
            if ((this.personalizacao?.modulosDesligados || []).includes(k)) return false;
            // Conversas junta o chat da equipe e o WhatsApp dos clientes: aparece se o plano tiver um dos dois.
            if (k === 'conversas') return this.temModulo('chat') || this.temModulo('whatsapp');
            return !DO_PLANO[k] || this.temModulo(DO_PLANO[k]);
        },
        /** { visivel, rotulo } de um campo fixo da oportunidade. */
        campoOp(k) {
            const c = this.personalizacao?.campos?.[k];
            return { visivel: k === 'valor' || c?.visivel !== false, rotulo: c?.rotulo || ORIGINAIS[k] };
        },
        /** Opções do campo "Tipo" (no e-commerce vira "Canal": WhatsApp, Loja virtual...). */
        tiposOp() {
            return this.personalizacao?.tipos?.length ? this.personalizacao.tipos : TIPOS_PADRAO;
        },
    },
});
