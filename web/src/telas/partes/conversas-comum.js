// Conversas: o que a tela (telas/Conversas.vue) e as conversas abertas (partes/ConversaEquipe.vue e
// partes/ConversaCanal.vue) dividem — as constantes e formatos do topo do antigo telas/conversas.js.

export const STATUS = { ENVIADA: '✓', ENTREGUE: '✓✓', LIDA: '✓✓', FALHOU: '!', SIMULADA: '•', RECEBIDA: '' };
export const NOME_STATUS = { ENVIADA: 'Enviada', ENTREGUE: 'Entregue', LIDA: 'Lida', FALHOU: 'Não enviada', SIMULADA: 'Registrada (não saiu)', RECEBIDA: 'Recebida' };
/** tipo da conversa -> [nome do selo, classe]. Uso: <span class="origem" :class="ORIGEM[tipo][1]">{{ ORIGEM[tipo][0] }}</span> */
export const ORIGEM = { pessoa: ['Equipe', 'equipe'], grupo: ['Grupo', 'grupo'], WHATSAPP: ['WhatsApp', 'zap'], EMAIL: ['E-mail', 'mail'] };

export const fone = n => {
    const d = String(n || '');
    const m = d.match(/^55(\d{2})(\d{4,5})(\d{4})$/);
    return m ? `(${m[1]}) ${m[2]}-${m[3]}` : (d.includes('@') ? d : '+' + d);
};

/** Hora (se foi hoje) ou dia/mês da última mensagem, para a lista. */
export const quandoCurto = iso => {
    if (!iso) return '';
    const d = new Date(iso), hoje = new Date();
    return d.toDateString() === hoje.toDateString() ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
        : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
};
