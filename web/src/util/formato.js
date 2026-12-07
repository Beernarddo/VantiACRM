// Formatos e constantes compartilhados pelas telas (funções puras, sem HTML e sem chamadas à API).
// Mesmos nomes e mesmos resultados do front antigo (ui.js + comum.js).

// ---------- dinheiro ----------
const BRL = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const BRL_CURTO = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
/** 1500.5 -> "R$ 1.500,50". */
export const reais = v => BRL.format(Number(v || 0));
/** 1500.5 -> "R$ 1.501" (sem centavos). */
export const reaisCurto = v => BRL_CURTO.format(Number(v || 0));

/** "1.500,50" / "1500.5" / "R$ 1.500" -> 1500.5 (null se vazio). Lança erro se não for número. */
export function lerValor(txt) {
    if (txt == null || String(txt).trim() === '') return null;
    let s = String(txt).replace(/[^\d,.-]/g, '');
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    if (Number.isNaN(n)) throw new Error('Valor inválido. Use só números, ex.: 1.500,00');
    return n;
}
/** Número -> texto do campo de valor ("1.500,50"); vazio se nulo ou zero. */
export const valorParaInput = v => (v == null || Number(v) === 0 ? '' : Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 2 }));

/** '' / null / undefined -> null; o resto vira número (ids e quantidades dos formulários). */
export const numOuNull = v => (v === undefined || v === null || v === '' ? null : Number(v));

// ---------- datas ----------
/** "2026-12-01..." -> "01/12/2026" ("—" se vazio). */
export function data(iso) {
    if (!iso) return '—';
    const [a, m, d] = String(iso).slice(0, 10).split('-');
    return `${d}/${m}/${a}`;
}

/** ISO -> "01/12/2026 14:30" ("—" se vazio). */
export function dataHora(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    return d.toLocaleDateString('pt-BR') + ' ' + d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
}

/** "Hoje 14:30", "Amanhã 09:00", "Ontem", "12/12 10:00" ("Sem prazo" se vazio). */
export function quando(iso) {
    if (!iso) return 'Sem prazo';
    const d = new Date(iso);
    const hoje = new Date(); hoje.setHours(0, 0, 0, 0);
    const dia = new Date(d); dia.setHours(0, 0, 0, 0);
    const delta = Math.round((dia - hoje) / 86400000);
    const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    const comHora = hora === '00:00' ? '' : ' ' + hora;
    if (delta === 0) return 'Hoje' + comHora;
    if (delta === 1) return 'Amanhã' + comHora;
    if (delta === -1) return 'Ontem' + comHora;
    const ddmm = d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: d.getFullYear() === hoje.getFullYear() ? undefined : '2-digit' });
    return ddmm + comHora;
}

/** Dias inteiros desde a data (0 se vazio ou no futuro). */
export function diasDesde(iso) {
    if (!iso) return 0;
    return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86400000));
}

/** Valor do input datetime-local ("2026-12-01T14:30") a partir de ISO. */
export const paraInputDataHora = iso => (iso ? String(iso).slice(0, 16) : '');
/** Valor do input date ("2026-12-01") a partir de ISO. */
export const paraInputData = iso => (iso ? String(iso).slice(0, 10) : '');
/** Hoje no fuso do navegador, "AAAA-MM-DD" (para value/max de input date). */
export const hojeIso = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

// ---------- telefones e documentos ----------
export const digitos = t => String(t || '').replace(/\D/g, '');
/** Celular BR (com DDD): 11 dígitos começando o número por 9. */
export const ehCelular = t => { const d = digitos(t).replace(/^55/, ''); return d.length === 11 && d[2] === '9'; };
export const linkWhats = t => 'https://wa.me/55' + digitos(t).replace(/^55/, '');
/** 14 dígitos -> "12.345.678/0001-90"; outro tamanho volta como veio. */
export const cnpjFmt = d => (d && String(d).length === 14 ? String(d).replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : (d || ''));

// ---------- nomes ----------
/** "Maria da Silva" -> "MD". */
export const iniciais = nome => String(nome || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase();
export function primeiroNome(nome) {
    return String(nome || '').trim().split(/\s+/)[0];
}

// ---------- rótulos ----------
export const NOME_PAPEL = { ADMIN: 'Administrador', GESTOR: 'Gestor', VENDEDOR: 'Vendedor' };
export const TIPO_ATIVIDADE = {
    TAREFA: 'Tarefa', REUNIAO: 'Reunião', LIGACAO: 'Ligação', EMAIL: 'E-mail', WHATSAPP: 'WhatsApp', NOTA: 'Nota',
};
export const RESULTADO_LIGACAO = {
    ATENDEU: 'Atendeu', NAO_ATENDEU: 'Não atendeu', CAIXA_POSTAL: 'Caixa postal', NUMERO_ERRADO: 'Número errado', RETORNAR: 'Pediu retorno',
};
export const STATUS_OP = { ABERTA: 'Aberta', GANHA: 'Ganha', PERDIDA: 'Perdida' };
export const STATUS_LEAD = { NOVO: 'Novo', EM_CONTATO: 'Em contato', QUALIFICADO: 'Qualificado', CONVERTIDO: 'Convertido', DESCARTADO: 'Descartado' };
export const SITUACAO = { PROSPECT: 'Prospect', CLIENTE: 'Cliente ativo', INATIVO: 'Inativo' };
/** Usados no "Marcar como perdida" quando a empresa não cadastrou os seus (Configurações › Motivos de perda). */
export const MOTIVOS_PERDA = ['Preço', 'Escolheu concorrente', 'Sem orçamento', 'Sem resposta', 'Não era o momento', 'Produto não atende'];

/** Valor de um campo personalizado como texto de ficha (null se vazio). */
export function valorCampo(c, v) {
    if (v == null || v === '') return null;
    if (c.tipo === 'SIM_NAO') return v === true || v === 'true' ? 'Sim' : 'Não';
    if (c.tipo === 'DATA') return data(v);
    if (c.tipo === 'NUMERO') return Number(v).toLocaleString('pt-BR');
    return String(v);
}

/** Colunas da tabela padrão (o que uma integração com outro CRM precisa preencher). */
export const LAYOUT_INTEGRACAO = {
    leads: [
        ['codigoExterno', 'Texto', 'Id do lead no outro CRM. Chave para atualizar sem duplicar.'],
        ['razaoSocial', 'Texto', 'Obrigatório.'],
        ['cnpj', 'Texto', 'Só números ou com pontuação.'],
        ['contatoNome', 'Texto', 'Pessoa de contato.'],
        ['telefone', 'Texto', ''],
        ['email', 'Texto', ''],
        ['interesse', 'Texto', 'Produto de interesse.'],
        ['status', 'NOVO, EM_CONTATO, QUALIFICADO, DESCARTADO', 'Padrão NOVO.'],
        ['campanha', 'Texto', ''],
        ['origem', 'Texto', 'Ex.: Site, Indicação.'],
        ['responsavel', 'E-mail do usuário', 'Vendedor dono do lead. "Sem responsável" deixa o lead na fila para a gestão distribuir.'],
        ['observacoes', 'Texto', ''],
    ],
    oportunidades: [
        ['codigoExterno', 'Texto', 'Id da oportunidade no outro CRM. Chave para atualizar sem duplicar.'],
        ['titulo', 'Texto', 'Obrigatório.'],
        ['empresa / cnpj', 'Texto', 'A empresa é achada pelo CNPJ ou cadastrada.'],
        ['produto', 'Texto', ''],
        ['tipo', 'Texto', 'Nova venda, Upgrade, Renovação...'],
        ['etapa', 'Nome da etapa', 'Uma das etapas do funil. Na API, ?criarEtapas=true cria no fim do funil a que não existir.'],
        ['status', 'ABERTA, GANHA, PERDIDA', ''],
        ['mensalidade', 'Número', ''],
        ['instalacao', 'Número', ''],
        ['valor', 'Número', 'Valor total.'],
        ['previsaoFechamento', 'Data (AAAA-MM-DD)', ''],
        ['dataFechamento', 'Data (AAAA-MM-DD)', 'Quando foi ganha ou perdida no outro CRM (não pode ser futura). Sem ela, vale o dia da importação.'],
        ['responsavel', 'E-mail do usuário', ''],
    ],
    contatos: [
        ['codigoExterno', 'Texto', 'Id do contato no outro CRM. Sem ele, o contato é reconhecido pelo nome ou pelo telefone dentro da mesma empresa.'],
        ['nome', 'Texto', 'Nome da pessoa. Sem nome mas com telefone, vira o departamento ou "Telefone" + o número.'],
        ['empresa / cnpj', 'Texto', 'A empresa (cliente) é achada pelo CNPJ ou pelo nome, ou cadastrada.'],
        ['email', 'Texto', ''],
        ['telefone', 'Texto', 'Fixo.'],
        ['celular', 'Texto', 'É por ele que o WhatsApp acha o contato.'],
        ['ramal', 'Texto', ''],
        ['cargo', 'Texto', ''],
        ['departamento', 'Texto', 'Setor. Ex.: Financeiro.'],
        ['papeis', 'Lista ou texto separado por vírgula', 'Legal, Cobrança, Autorização, Instalação.'],
        ['papelLegal, papelCobranca, papelAutorizacao, papelInstalacao', 'true/false ou sim/não', 'Opcionais: um campo por papel, para quem não manda a lista.'],
        ['observacoes', 'Texto', ''],
        ['responsavel', 'E-mail do usuário', ''],
    ],
    contratos: [
        ['codigoExterno', 'Texto', 'Id do contrato no outro sistema. Chave para atualizar sem duplicar.'],
        ['empresa / cnpj', 'Texto', 'Obrigatório. O cliente é achado pelo CNPJ ou pelo nome, ou cadastrado (já como cliente).'],
        ['numero', 'Texto', 'Número do contrato. Sem codigoExterno, evita duplicar dentro do mesmo cliente.'],
        ['produto', 'Texto', 'Obrigatório.'],
        ['valorMensal', 'Número', ''],
        ['valorInstalacao', 'Número', ''],
        ['quantidade', 'Número', 'Padrão 1.'],
        ['dataInicio', 'Data (AAAA-MM-DD)', 'Ativação.'],
        ['prazoMeses', 'Número inteiro', 'Vencimento = início + prazo. Zero ou vazio = sem prazo.'],
        ['renovacaoAutomatica', 'true/false ou sim/não', ''],
        ['status', 'ATIVO, ENCERRADO, CANCELADO', 'Padrão ATIVO.'],
        ['dataFim', 'Data (AAAA-MM-DD)', 'Quando encerrou ou foi cancelado.'],
        ['observacoes', 'Texto', ''],
    ],
};
