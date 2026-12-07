// "Enviar mensagem" com modelo: monta o texto com as variáveis, abre o WhatsApp (wa.me) ou o
// e-mail (mailto) e registra o contato no histórico do cliente automaticamente.
import { api } from './api.js';
import { html, modal, aoEnviar, aviso } from './ui.js';
import { linkWhats } from './comum.js';

let cacheModelos = null;
export const modelos = () => (cacheModelos ||= api.get('/api/modelos').catch(e => { cacheModelos = null; throw e; }));
export const esquecerModelos = () => { cacheModelos = null; };

export const VARIAVEIS = {
    '{primeiro_nome}': 'primeiro nome do contato', '{nome}': 'nome completo do contato',
    '{empresa}': 'empresa do cliente', '{vendedor}': 'seu nome', '{minha_empresa}': 'sua empresa',
};

export function preencher(texto, v) {
    return String(texto || '')
        .replaceAll('{primeiro_nome}', (v.nome || '').split(' ')[0])
        .replaceAll('{nome}', v.nome || '')
        .replaceAll('{empresa}', v.empresa || '')
        .replaceAll('{vendedor}', v.vendedor || '')
        .replaceAll('{minha_empresa}', v.minhaEmpresa || '');
}

/**
 * canal: 'WHATSAPP' | 'EMAIL'; destino: telefone ou e-mail; contato {id, nome}; org {id, nome}.
 * Devolve true quando a mensagem foi aberta e registrada.
 */
export async function enviarMensagem(ctx, { canal, destino, contato, org }) {
    const [todos, estado] = await Promise.all([modelos().catch(() => []), api.get('/api/mensagens/estado').catch(() => ({}))]);
    const lista = todos.filter(m => m.canal === canal);
    // Canal ligado em Configurações: a mensagem sai pelo Vantia e fica em Conversas. Senão, abre o app do aparelho.
    const peloVantia = canal === 'WHATSAPP' ? !!estado.whatsapp : !!estado.email;
    const vars = { nome: contato?.nome, empresa: org?.nome, vendedor: ctx.eu.usuario.nome, minhaEmpresa: ctx.eu.empresa.nome };
    const whats = canal === 'WHATSAPP';
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${whats ? 'WhatsApp' : 'E-mail'} para ${contato?.nome || destino}</h2>
            <p class="suave">${destino}${org ? ' · ' + org.nome : ''}</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="msg-modelo">Modelo</label>
                    <select id="msg-modelo"><option value="">Mensagem livre</option>
                        ${lista.map(m => html`<option value="${m.id}">${m.nome}</option>`)}</select>
                    ${lista.length ? '' : html`<div class="dica">Crie modelos em Configurações › Modelos de mensagem.</div>`}</div>
                ${whats ? '' : html`<div class="campo"><label for="msg-assunto">Assunto</label><input id="msg-assunto" name="assunto" maxlength="160"></div>`}
                <div class="campo"><label for="msg-texto">Mensagem</label><textarea id="msg-texto" name="texto" rows="7" maxlength="1900"></textarea></div>
                <label class="tipo" style="margin-bottom:12px"><input type="checkbox" name="registrar" value="true" ${org ? 'checked' : 'disabled'}>
                    <span>Registrar no relacionamento do cliente</span></label>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">${peloVantia ? 'Enviar' : whats ? 'Abrir no WhatsApp' : 'Abrir no e-mail'}</button>
                </div>
            </form>`);
        const form = el.querySelector('form');
        el.querySelector('#msg-modelo').addEventListener('change', e => {
            const m = lista.find(x => String(x.id) === e.target.value);
            form.texto.value = m ? preencher(m.corpo, vars) : '';
            if (!whats) form.assunto.value = m ? preencher(m.assunto, vars) : '';
        });
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(form, async d => {
            const texto = (d.texto || '').trim();
            if (!texto) throw new Error('Escreva a mensagem ou escolha um modelo.');
            if (peloVantia) {
                const m = await api.post('/api/mensagens', {
                    canal, para: destino, contatoId: contato?.id || null, organizacaoId: org?.id || null, assunto: d.assunto, texto,
                });
                if (m.status === 'FALHOU') throw new Error(m.erro || 'A mensagem não foi enviada.');
                if (d.registrar === 'true' && org) {
                    await api.post(`/api/organizacoes/${org.id}/relacionamentos`, {
                        tipo: whats ? 'WhatsApp' : 'E-mail', contatoId: contato?.id || null,
                        descricao: ((whats ? '' : (d.assunto ? 'Assunto: ' + d.assunto + '\n' : '')) + texto).slice(0, 2000),
                    });
                }
                fechar();
                aviso(m.status === 'SIMULADA' ? 'Mensagem registrada (o servidor de e-mail ainda não está configurado).' : 'Mensagem enviada. A conversa fica em Conversas.');
                return resolve(true);
            }
            // Abre já (antes do await) para o navegador não bloquear a nova aba.
            const url = whats ? linkWhats(destino) + '?text=' + encodeURIComponent(texto)
                : `mailto:${destino}?subject=${encodeURIComponent(d.assunto || '')}&body=${encodeURIComponent(texto)}`;
            if (whats) window.open(url, '_blank', 'noopener'); else location.href = url;
            if (d.registrar === 'true' && org) {
                const modelo = lista.find(x => String(x.id) === el.querySelector('#msg-modelo').value);
                const desc = (modelo ? `[${modelo.nome}] ` : '') + (whats ? '' : (d.assunto ? 'Assunto: ' + d.assunto + '\n' : '')) + texto;
                await api.post(`/api/organizacoes/${org.id}/relacionamentos`, {
                    tipo: whats ? 'WhatsApp' : 'E-mail', descricao: desc.slice(0, 2000), contatoId: contato?.id || null,
                });
            }
            fechar();
            aviso(d.registrar === 'true' && org ? 'Mensagem aberta e registrada no histórico.' : 'Mensagem aberta.');
            resolve(true);
        });
    });
}
