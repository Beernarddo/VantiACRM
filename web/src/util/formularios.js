// Os formulários-modal compartilhados, com os mesmos nomes do front antigo (comum.js, mensagem.js, mesclar.js).
// Cada função abre o componente correspondente (componentes/Form*.vue) com abrirModal e devolve uma Promise
// com o mesmo resultado de antes. A diferença: não existe mais o primeiro argumento `ctx`.
//
//   import { formOportunidade, formAtividade, confirmar } from '@/util/formularios.js';
//   if (await formOportunidade({ op, etapas })) recarregar();
import { abrirModal, confirmar } from './modais.js';
import FormOportunidade from '../componentes/FormOportunidade.vue';
import FormOrganizacao from '../componentes/FormOrganizacao.vue';
import FormContato from '../componentes/FormContato.vue';
import FormAtividade from '../componentes/FormAtividade.vue';
import FormLead from '../componentes/FormLead.vue';
import FormConverter from '../componentes/FormConverter.vue';
import FormImportar from '../componentes/FormImportar.vue';
import MostrarLayout from '../componentes/MostrarLayout.vue';
import FormPerder from '../componentes/FormPerder.vue';
import FormPosVenda from '../componentes/FormPosVenda.vue';
import FormRelacionamento from '../componentes/FormRelacionamento.vue';
import FormMensagem from '../componentes/FormMensagem.vue';
import FormMesclar from '../componentes/FormMesclar.vue';

export { abrirModal, confirmar };

/** Nova/editar oportunidade. { op?, etapas?, inicial?: { etapaId, produto, organizacao, contato } } -> oportunidade salva | null. */
export const formOportunidade = ({ op, etapas, inicial } = {}) => abrirModal(FormOportunidade, { op, etapas, inicial });

/** Cadastrar/editar cliente. -> cliente salvo | null. */
export const formOrganizacao = org => abrirModal(FormOrganizacao, { org });

/** Novo/editar contato. inicial = { organizacao: { id, nome } }. -> contato salvo | null. */
export const formContato = (contato, inicial) => abrirModal(FormContato, { contato, inicial });

/**
 * Nova/editar atividade. { atividade?, vinculo?: { oportunidadeId?, contatoId?, organizacaoId?, rotulo? },
 * tipoInicial?: 'TAREFA' | 'LIGACAO' | 'NOTA' ..., prazoInicial?: '2026-12-10T09:00' } -> atividade salva | null.
 */
export const formAtividade = ({ atividade, vinculo, tipoInicial, prazoInicial } = {}) =>
    abrirModal(FormAtividade, { atividade, vinculo, tipoInicial, prazoInicial });

/** Novo/editar lead. -> lead salvo | { convertido: oportunidade } | { excluido: true } | null. */
export const formLead = lead => abrirModal(FormLead, { lead });

/** Gera a oportunidade a partir do lead. -> oportunidade | null. */
export const formConverter = lead => abrirModal(FormConverter, { lead });

/** Importação de planilha CSV. qual: 'leads' | 'oportunidades'. -> true se algo foi gravado. */
export const formImportar = async qual => !!(await abrirModal(FormImportar, { qual }));

/** Mostra os campos da tabela de 'leads' ou 'oportunidades'. */
export const mostrarLayout = qual => abrirModal(MostrarLayout, { qual });

/** Marcar como perdida. -> oportunidade atualizada | null. */
export const formPerder = op => abrirModal(FormPerder, { op });

/** Editar pós-venda do cliente. -> cliente salvo | null. */
export const formPosVenda = org => abrirModal(FormPosVenda, { org });

/** Registrar (ou corrigir) um contato feito com o cliente. -> true | false. */
export const formRelacionamento = async (org, contatos, { registro, tipoInicial, contatoId } = {}) =>
    !!(await abrirModal(FormRelacionamento, { org, contatos, registro, tipoInicial, contatoId }));

/** "Enviar mensagem" com modelo. canal: 'WHATSAPP' | 'EMAIL'; contato e org: { id, nome }. -> true | false. */
export const enviarMensagem = async ({ canal, destino, contato, org }) =>
    !!(await abrirModal(FormMensagem, { canal, destino, contato, org }));

/** "Mesclar duplicado": junta outro cadastro neste cliente. -> true | false. */
export const mesclar = async principal => !!(await abrirModal(FormMesclar, { principal }));
