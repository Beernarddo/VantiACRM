// Estado compartilhado entre as telas do CRM (ex.: o que foi buscado vira o "Criar lead").
// filtros: os da tabela de clientes do Buscar (sobrevivem entre visitas à tela).
// (de telas/crm-estado.js)
export const crmEstado = {
    ultimaBusca: '', prefillLead: null,
    filtros: { situacao: 'CLIENTE', farol: '', resp: '', contato: '' },
};
