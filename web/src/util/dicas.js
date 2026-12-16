// Dicas ao passar o mouse (ou ao focar pelo teclado) em todo o app: colunas, indicadores, botões, filtros,
// selos e campos ganham um "title" com o que significam. Funciona sozinho em qualquer tela, sem mexer
// nelas: quando o mouse chega num elemento sem title, procura a descrição pelo texto dele neste dicionário.
// Sem descrição no dicionário, usa o aria-label ou o placeholder; links viram "Abrir ...".
// Para uma dica específica numa tela, ponha title="..." (ou data-dica="...") no próprio elemento: tem prioridade.

const D = {
    // ---------- previsão ----------
    'Categoria': 'Quanto o vendedor aposta que a oportunidade fecha no mês: Compromisso (garante), Melhor caso (pode fechar), Pipeline (em andamento, sem aposta) ou Fora da previsão (não conta). Escolha "Realizada" quando a venda fechar: ela sai da previsão e entra nas Metas.',
    'Compromisso': 'Oportunidades que o vendedor garante fechar no mês. Entram na previsão (previsão = ganho + compromisso).',
    'Melhor caso': 'Oportunidades que podem fechar no mês se tudo der certo. Não entram na previsão; mostram até onde dá para chegar.',
    'Pipeline': 'Oportunidades em andamento, sem aposta de fechamento no mês. Não entram na previsão.',
    'Realizada': 'Venda fechada: a oportunidade é marcada como ganha, sai da previsão e passa a contar em "Já ganho" e nas Metas do mês.',
    'Fora da previsão': 'O vendedor tirou a oportunidade do mês: não conta em nenhum número da previsão.',
    'Previsão': 'Quanto se espera vender no mês: o que já foi ganho mais o compromisso dos vendedores (ou o valor ajustado pelo gestor). Na lista, é a data prevista para fechar.',
    'Já ganho': 'Soma das vendas fechadas (ganhas) neste mês.',
    'Ganho': 'Soma das vendas fechadas (ganhas) no mês.',
    'Meta': 'Meta de vendas cadastrada para o mês.',
    '% meta': 'Quanto da meta a previsão representa.',
    'Ajustar': 'O gestor informa o número em que acredita para este vendedor; ele substitui o calculado no total.',
    'Este mês': 'Volta para o mês atual.',
    'Só este mês': 'Mostra só as oportunidades com previsão de fechamento neste mês.',
    'Incluir vencidas': 'Inclui as oportunidades abertas cuja previsão de fechamento já passou (meses anteriores). Elas também passam a contar nos números.',
    'Mês anterior': 'Mostra o mês anterior.',
    'Próximo mês': 'Mostra o mês seguinte.',

    // ---------- clientes ----------
    'Cliente': 'Empresa cadastrada. Clique para abrir a ficha.',
    'Situação': 'Prospect (ainda não comprou), Cliente ativo (tem contrato) ou Inativo (deixou de ser cliente).',
    'Prospect': 'Empresa que ainda não comprou: está sendo prospectada.',
    'Cliente ativo': 'Empresa com contrato ativo.',
    'Inativo': 'Empresa que deixou de ser cliente.',
    'Farol': 'Saúde do cliente no pós-venda: Verde (tudo bem), Amarelo (atenção) ou Vermelho (risco de perder).',
    'Verde': 'Farol verde: cliente satisfeito, relação em dia.',
    'Amarelo': 'Farol amarelo: pede atenção (reclamação, queda de uso ou de faturamento).',
    'Vermelho': 'Farol vermelho: risco de perder o cliente.',
    'sem farol': 'Ninguém classificou a saúde deste cliente ainda.',
    'Sem farol': 'Clientes que ainda não têm farol definido.',
    'Todos os faróis': 'Mostra os clientes de qualquer farol.',
    'Responsável': 'Pessoa da equipe que cuida deste registro.',
    'sem responsável': 'Ninguém da equipe cuida deste registro ainda.',
    'Sem responsável': 'Registros que ainda não têm ninguém da equipe cuidando.',
    'Último contato': 'Data do último relacionamento registrado com o cliente (ligação, e-mail, reunião...).',
    'nunca': 'Nenhum relacionamento registrado com este cliente.',
    'Periodicidade': 'De quanto em quanto tempo o cliente deve ser contatado. Passou do prazo, fica "fora da periodicidade".',
    'Status pós-venda': 'Como está o cliente no acompanhamento de pós-venda.',
    'Contratos': 'Contratos ativos do cliente e o valor mensal somado.',
    'Faturamento': 'Valor faturado no último mês com dado, e a variação contra o mês anterior.',
    'Sem contato +30d': 'Clientes sem nenhum relacionamento registrado há mais de 30 dias (ou nunca).',
    'Limpar filtros': 'Volta todos os filtros ao padrão.',
    'Cadastrar cliente': 'Cadastra uma nova empresa.',
    'Mostrar mais': 'Carrega a próxima página da lista.',

    // ---------- oportunidades e leads ----------
    'Oportunidade': 'Negociação de venda em andamento com um cliente. Clique para abrir.',
    'Valor': 'Valor da oportunidade (soma dos itens, ou o valor informado à mão).',
    'Status': 'Situação atual do registro.',
    'Aberta': 'Oportunidade ainda em negociação.',
    'Ganha': 'Venda fechada.',
    'Perdida': 'Negociação encerrada sem venda.',
    'Ganhas': 'Oportunidades fechadas com venda no período.',
    'Perdidas': 'Oportunidades encerradas sem venda no período.',
    'Criadas': 'Oportunidades criadas no período.',
    'Em aberto': 'Oportunidades ainda em negociação.',
    'Conversão': 'Quantas das oportunidades encerradas viraram venda (ganhas ÷ ganhas + perdidas).',
    'Ticket médio': 'Valor médio de cada venda ganha.',
    'Valor ganho': 'Soma do valor das vendas ganhas.',
    'Vendido': 'Soma do valor das vendas ganhas.',
    'Novo': 'Lead que ainda não foi trabalhado.',
    'Novos': 'Leads que ainda não foram trabalhados.',
    'Em contato': 'Lead que já está sendo contatado.',
    'Qualificado': 'Lead com perfil confirmado, pronto para virar oportunidade.',
    'Convertido': 'Lead que virou oportunidade ou cliente.',
    'Convertidos': 'Leads que viraram oportunidade ou cliente.',
    'Descartado': 'Lead sem perfil ou que não existe mais.',
    'Descartados': 'Leads sem perfil ou que não existem mais.',
    'Nota': 'Pontuação do lead de 0 a 100: quanto mais alta, mais chance de virar venda.',
    'Razão social': 'Nome jurídico da empresa.',
    'CNPJ': 'Cadastro Nacional da Pessoa Jurídica da empresa.',
    'Origem': 'De onde veio o lead ou a oportunidade (site, indicação, importação...).',
    'Criar lead': 'Cadastra um novo lead com o que foi buscado.',
    'Abrir': 'Abre o registro.',

    // ---------- atividades e geral ----------
    'Atrasadas': 'Atividades com prazo vencido e ainda não concluídas.',
    'Para hoje': 'Atividades com prazo para hoje.',
    'Próximos 7 dias': 'Atividades com prazo nos próximos 7 dias.',
    'Concluídas': 'Atividades já feitas.',
    'Quando': 'Data e hora do registro.',
    'Quem': 'Pessoa que fez a ação.',
    'Mês': 'Mês de referência.',
    'Variação': 'Diferença em relação ao mês anterior.',
    'Contra o mês anterior': 'Diferença em relação ao mês anterior.',
    'Vendedor': 'Pessoa da equipe de vendas.',
    'Código': 'Identificador do registro.',
    'Telefone': 'Telefone principal.',
    'E-mail': 'Endereço de e-mail.',
    'Papel': 'Nível de acesso: Administrador, Gestor ou Vendedor.',
    'Papéis': 'Funções do contato na empresa (decisor, financeiro, técnico...).',
    'Salvar': 'Grava as alterações.',
    'Cancelar': 'Fecha sem gravar.',
    'Excluir': 'Apaga o registro (pede confirmação).',
    'Editar': 'Altera os dados do registro.',
    'Todos': 'Sem filtro: mostra tudo.',
    'Todas': 'Sem filtro: mostra tudo.',
};

// Nomes internos (valores de <option>) que também têm descrição.
const VALORES = {
    REALIZADA: 'Realizada', COMPROMISSO: 'Compromisso', MELHOR_CASO: 'Melhor caso', PIPELINE: 'Pipeline', OMITIDA: 'Fora da previsão',
    PROSPECT: 'Prospect', CLIENTE: 'Cliente ativo', INATIVO: 'Inativo', SEM: 'Sem farol',
};

const ALVOS = 'th, button, select, a, label, summary, input, textarea, .chip, .selo, .farol, .indicador, [role=tab], [data-dica]';

/** Texto "limpo" para procurar no dicionário: sem emoji, sem contagem no fim, sem espaços extras. */
function limpo(t) {
    return (t || '').replace(/[\u{1F300}-\u{1FAFF}☀-➿⏰-⏿‹›]/gu, '')
        .replace(/\s+/g, ' ').replace(/\s*\(?\d[\d.,]*\)?\s*$/, '').trim();
}
function procurar(t) {
    const k = limpo(t);
    if (!k) return null;
    if (D[k]) return D[k];
    const sem = k.replace(/[:…]+$/, '');
    if (D[sem]) return D[sem];
    // começa com uma chave conhecida ("Mostrar mais (20 de 300)", "Incluir vencidas 379")
    const chave = Object.keys(D).filter(c => c.length > 3 && sem.startsWith(c)).sort((a, b) => b.length - a.length)[0];
    return chave ? D[chave] : null;
}

function dica(el) {
    if (el.dataset.dica) return el.dataset.dica;
    if (el.matches('select')) {
        const rotulo = el.closest('label')?.querySelector('span')?.textContent || el.getAttribute('aria-label') || '';
        const op = el.selectedOptions?.[0];
        const geral = procurar(rotulo) || procurar(rotulo.split(' de ')[0]);
        const escolhida = op && (procurar(VALORES[op.value] || op.textContent));
        for (const o of el.options) if (!o.title) { const d = procurar(VALORES[o.value] || o.textContent); if (d) o.title = d; }
        return [geral, escolhida && escolhida !== geral ? (op.textContent.trim() + ': ' + escolhida) : null].filter(Boolean).join('\n') || rotulo || null;
    }
    if (el.matches('.indicador')) return procurar(el.querySelector('.rotulo-ind')?.textContent);
    if (el.matches('input, textarea')) return procurar(el.closest('label')?.querySelector('span')?.textContent) || el.getAttribute('aria-label') || el.placeholder || null;
    const txt = el.textContent;
    const achada = procurar(txt) || procurar(el.getAttribute('aria-label'));
    if (achada) return achada;
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    if (el.matches('a[href^="#/"]') && limpo(txt)) return 'Abrir ' + limpo(txt);
    return null;
}

function aoPassar(ev) {
    const el = ev.target.closest?.(ALVOS);
    if (!el || el.hasAttribute('title') || el.dataset.dicaVista === '1' && !el.matches('select')) return;
    el.dataset.dicaVista = '1';
    const d = dica(el);
    if (d) el.setAttribute('title', d);
}
// select muda de valor: a dica acompanha a opção escolhida.
function aoMudar(ev) {
    if (ev.target.matches?.('select') && ev.target.dataset.dicaVista) { ev.target.removeAttribute('title'); aoPassar(ev); }
}

document.addEventListener('mouseover', aoPassar, { passive: true });
document.addEventListener('focusin', aoPassar);
document.addEventListener('change', aoMudar);
