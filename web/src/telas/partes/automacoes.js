// Apoio da tela de Automações (Automacoes.vue e FormAutomacao.vue): os gatilhos e as ações que existem.

export const TIPOS = {
    LEAD_PARADO: { nome: 'Lead parado', ajuda: 'Lead novo ou em contato sem nenhuma atualização há X dias.', dias: true, titulo: 'Retomar contato com {lead}', acoes: ['TAREFA'] },
    OPORTUNIDADE_PARADA: { nome: 'Oportunidade parada', ajuda: 'Oportunidade aberta sem atualização há X dias.', dias: true, titulo: 'Follow-up: {oportunidade}', acoes: ['TAREFA'] },
    FORA_PERIODICIDADE: { nome: 'Cliente fora da periodicidade', ajuda: 'Cliente ativo que passou do prazo de contato definido no pós-venda.', titulo: 'Contato de relacionamento: {cliente}', acoes: ['TAREFA'] },
    VENDA_GANHA: { nome: 'Venda ganha', ajuda: 'Assim que a oportunidade é ganha (implantação, boas-vindas, pós-venda).', titulo: 'Implantação: {cliente}', acoes: ['TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
    ENTROU_ETAPA: { nome: 'Entrou na etapa', ajuda: 'Quando a oportunidade é criada ou movida para a etapa escolhida.', etapa: true, titulo: 'Follow-up da proposta: {oportunidade}', acoes: ['TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
    CAMPO_PREENCHIDO: { nome: 'Campo preenchido', ajuda: 'Quando um campo da oportunidade, que estava vazio, é preenchido (ex.: "Itens da proposta" → mover para Proposta).', campo: true, titulo: 'Próximo passo: {oportunidade}', acoes: ['ETAPA', 'TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
};

export const ACOES = {
    TAREFA: 'Criar tarefa para o responsável',
    RESPONSAVEL: 'Trocar o responsável',
    ETAPA: 'Mover para outra etapa',
    MENSAGEM: 'Deixar e-mail/WhatsApp pronto (modelo)',
};

/** Frase que resume a regra: "Entrou em "Proposta" → tarefa "..." para hoje". x = { etapas, campos, modelos, usuarios }. */
export function descrever(a, x) {
    const t = TIPOS[a.tipo];
    const quando = a.tipo === 'ENTROU_ETAPA' ? `Entrou em "${x.etapas.find(e => e.id === a.etapaId)?.nome || 'etapa removida'}"`
        : a.tipo === 'CAMPO_PREENCHIDO' ? `Preencheu "${x.campos.find(c => c.chave === a.campo)?.nome || a.campo}"`
        : t.dias ? `${t.nome} há ${a.dias} dia(s)` : t.nome;
    const prazo = a.prazoDias === 0 ? 'para hoje' : `para daqui a ${a.prazoDias} dia(s)`;
    const faz = a.acao === 'RESPONSAVEL' ? `passa para ${x.usuarios.find(u => u.id === a.usuarioId)?.nome || 'usuário removido'}`
        : a.acao === 'ETAPA' ? `move para "${x.etapas.find(e => e.id === a.etapaDestinoId)?.nome || 'etapa removida'}"`
        : a.acao === 'MENSAGEM' ? `deixa pronto "${x.modelos.find(m => m.id === a.modeloId)?.nome || 'modelo removido'}" ${prazo}`
        : `tarefa "${a.titulo}" ${prazo}`;
    return `${quando} → ${faz}`;
}
