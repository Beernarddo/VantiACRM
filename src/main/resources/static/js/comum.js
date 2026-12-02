// Peças compartilhadas pelas telas de vendas: formatos, campos de busca, formulários em modal.
import { api } from './api.js';
import { html, esc, modal, aoEnviar, aviso, montar } from './ui.js';
import { campoOp, tiposOp } from './perfil.js';

// ---------- formatos ----------
const BRL = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const BRL_CURTO = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
export const reais = v => BRL.format(Number(v || 0));
export const reaisCurto = v => BRL_CURTO.format(Number(v || 0));

export function data(iso) {
    if (!iso) return '—';
    const [a, m, d] = String(iso).slice(0, 10).split('-');
    return `${d}/${m}/${a}`;
}

/** "hoje 14:30", "amanhã 09:00", "ontem", "12/12 10:00". */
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

export function diasDesde(iso) {
    if (!iso) return 0;
    return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86400000));
}

/** Valor do input datetime-local ("2026-12-01T14:30") a partir de ISO, e vice-versa. */
export const paraInputDataHora = iso => (iso ? String(iso).slice(0, 16) : '');
export const paraInputData = iso => (iso ? String(iso).slice(0, 10) : '');

/** "1.500,50" / "1500.5" / "R$ 1.500" -> 1500.5 (null se vazio). */
export function lerValor(txt) {
    if (txt == null || String(txt).trim() === '') return null;
    let s = String(txt).replace(/[^\d,.-]/g, '');
    if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.');
    const n = Number(s);
    if (Number.isNaN(n)) throw new Error('Valor inválido. Use só números, ex.: 1.500,00');
    return n;
}
export const valorParaInput = v => (v == null || Number(v) === 0 ? '' : Number(v).toLocaleString('pt-BR', { minimumFractionDigits: 2 }));

export const TIPO_ATIVIDADE = {
    TAREFA: 'Tarefa', REUNIAO: 'Reunião', LIGACAO: 'Ligação', EMAIL: 'E-mail', WHATSAPP: 'WhatsApp', NOTA: 'Nota',
};
export const RESULTADO_LIGACAO = {
    ATENDEU: 'Atendeu', NAO_ATENDEU: 'Não atendeu', CAIXA_POSTAL: 'Caixa postal', NUMERO_ERRADO: 'Número errado', RETORNAR: 'Pediu retorno',
};
export const STATUS_OP = { ABERTA: 'Aberta', GANHA: 'Ganha', PERDIDA: 'Perdida' };
export const STATUS_LEAD = { NOVO: 'Novo', EM_CONTATO: 'Em contato', QUALIFICADO: 'Qualificado', CONVERTIDO: 'Convertido', DESCARTADO: 'Descartado' };
export const SITUACAO = { PROSPECT: 'Prospect', CLIENTE: 'Cliente ativo', INATIVO: 'Inativo' };
export const seloSituacao = s => html`<span class="selo ${s === 'CLIENTE' ? 'verde' : s === 'INATIVO' ? 'cinza' : 'azul'}">${SITUACAO[s] || s}</span>`;
export const seloFarol = f => f
    ? html`<span class="farol farol-${String(f).toLowerCase()}"><span class="bolinha" aria-hidden="true"></span>${f}</span>`
    : html`<span class="suave">sem farol</span>`;

// ---------- campos personalizados ----------
const cacheCampos = {};
/** Campos ativos de CLIENTE, CONTATO, LEAD ou OPORTUNIDADE (em cache na sessão). */
export const camposDe = ent => (cacheCampos[ent] ||= api.get('/api/campos?entidade=' + ent).catch(() => { delete cacheCampos[ent]; return []; }));
export const esquecerCampos = () => { for (const k in cacheCampos) delete cacheCampos[k]; };

const valorCampo = (c, v) => {
    if (v == null || v === '') return null;
    if (c.tipo === 'SIM_NAO') return v === true || v === 'true' ? 'Sim' : 'Não';
    if (c.tipo === 'DATA') return data(v);
    if (c.tipo === 'NUMERO') return Number(v).toLocaleString('pt-BR');
    return String(v);
};

/** Inputs dos campos personalizados, para os formulários. */
export function htmlCampos(defs, valores = {}) {
    if (!defs || !defs.length) return html``;
    return html`<div class="grade-2 compacta campos-extras">${defs.map(c => {
        const id = 'x-' + c.id, nome = 'x_' + c.id, v = valores?.[c.id] ?? '';
        const rotulo = html`<label for="${id}">${c.nome}${c.obrigatorio ? ' *' : ''}</label>`;
        let campo;
        if (c.tipo === 'LISTA') campo = html`<select id="${id}" name="${nome}"><option value="">—</option>${c.opcoes.map(o => html`<option ${o === v ? 'selected' : ''}>${o}</option>`)}</select>`;
        else if (c.tipo === 'SIM_NAO') campo = html`<select id="${id}" name="${nome}"><option value="">—</option>
            <option value="true" ${v === true ? 'selected' : ''}>Sim</option><option value="false" ${v === false ? 'selected' : ''}>Não</option></select>`;
        else if (c.tipo === 'DATA') campo = html`<input id="${id}" name="${nome}" type="date" value="${v}">`;
        else if (c.tipo === 'NUMERO') campo = html`<input id="${id}" name="${nome}" inputmode="decimal" value="${v === '' ? '' : Number(v).toLocaleString('pt-BR')}">`;
        else campo = html`<input id="${id}" name="${nome}" maxlength="500" value="${v}">`;
        return html`<div class="campo">${rotulo}${campo}</div>`;
    })}</div>`;
}

/** Lê os valores dos campos personalizados de um <form> (para mandar como "extras"). */
export function lerCampos(form, defs) {
    if (!defs || !defs.length) return undefined;
    const out = {};
    for (const c of defs) {
        const el = form.querySelector(`[name="x_${c.id}"]`);
        if (!el) continue;
        out[c.id] = c.tipo === 'SIM_NAO' ? (el.value === '' ? '' : el.value === 'true') : el.value;
    }
    return out;
}

/** Linhas <dt>/<dd> dos campos personalizados preenchidos, para as fichas. */
export function mostrarCampos(defs, valores) {
    return html`${(defs || []).map(c => {
        const v = valorCampo(c, valores?.[c.id]);
        return v == null ? '' : html`<div><dt>${c.nome}</dt><dd>${v}</dd></div>`;
    })}`;
}

// ---------- telefones ----------
export const digitos = t => String(t || '').replace(/\D/g, '');
/** Celular BR (com DDD): 11 dígitos começando o número por 9. */
export const ehCelular = t => { const d = digitos(t).replace(/^55/, ''); return d.length === 11 && d[2] === '9'; };
export const linkWhats = t => 'https://wa.me/55' + digitos(t).replace(/^55/, '');
/** Botões ligar / WhatsApp / e-mail de um contato. */
export function botoesContato({ celular, telefone, ramal, email }) {
    return html`
        ${celular ? html`<a class="botao secundario mini" href="tel:${digitos(celular)}" title="Ligar">📞 ${celular}</a>` : ''}
        ${celular && ehCelular(celular) ? html`<a class="botao secundario mini" href="${linkWhats(celular)}" target="_blank" rel="noopener" data-acao-contato="WhatsApp" data-destino="${celular}">WhatsApp</a>` : ''}
        ${telefone ? html`<a class="botao secundario mini" href="tel:${digitos(telefone)}" title="Ligar">📞 ${telefone}${ramal ? ' r. ' + ramal : ''}</a>` : ''}
        ${telefone && !celular && ehCelular(telefone) ? html`<a class="botao secundario mini" href="${linkWhats(telefone)}" target="_blank" rel="noopener" data-acao-contato="WhatsApp" data-destino="${telefone}">WhatsApp</a>` : ''}
        ${email ? html`<a class="botao secundario mini" href="mailto:${email}" data-acao-contato="E-mail" data-destino="${email}">✉ ${email}</a>` : ''}`;
}

let cacheOpcoesCrm = null;
export const opcoesCrm = () => (cacheOpcoesCrm ||= api.get('/api/crm/opcoes').catch(e => { cacheOpcoesCrm = null; throw e; }));

/** Editar pós-venda (farol, periodicidade, status, potencial, share, PA, comentário). */
export async function formPosVenda(org) {
    const op = await opcoesCrm();
    const sel = (nome, lista, atual, vazio = '—') => html`<select id="pv-${nome}" name="${nome}"><option value="">${vazio}</option>
        ${lista.map(v => html`<option ${v === atual ? 'selected' : ''}>${v}</option>`)}</select>`;
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Pós-venda</h2>
            <p class="suave">${org.nome}</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="pv-farol">Farol</label>${sel('farol', op.farois, org.farol, 'Sem farol')}
                        <div class="dica">Roxo = cliente que não deve ser contatado.</div></div>
                    <div class="campo"><label for="pv-periodicidade">Periodicidade de contato</label>${sel('periodicidade', op.periodicidades, org.periodicidade)}</div>
                </div>
                <div class="campo"><label for="pv-statusPosVenda">Status do pós-venda</label>${sel('statusPosVenda', op.motivos, org.statusPosVenda)}</div>
                <div class="grade-3 compacta">
                    <div class="campo"><label for="pv-pot">Potencial (R$)</label><input id="pv-pot" name="potencial" inputmode="decimal" value="${valorParaInput(org.potencial)}"></div>
                    <div class="campo"><label for="pv-share">Share (%)</label><input id="pv-share" name="share" inputmode="decimal" value="${org.share ?? ''}"></div>
                    <div class="campo"><label for="pv-pa">Qtd. de PA</label><input id="pv-pa" name="quantidadePa" type="number" min="0" value="${org.quantidadePa ?? ''}"></div>
                </div>
                <div class="campo"><label for="pv-com">Comentário</label><textarea id="pv-com" name="comentario" maxlength="3000" rows="3">${org.comentarioPosVenda || ''}</textarea></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            const salvo = await api.put(`/api/organizacoes/${org.id}/pos-venda`, {
                farol: d.farol || null, periodicidade: d.periodicidade || null, statusPosVenda: d.statusPosVenda || null,
                potencial: lerValor(d.potencial), share: lerValor(d.share), quantidadePa: numOuNull(d.quantidadePa),
                comentario: d.comentario,
            });
            fechar();
            aviso('Pós-venda salvo.');
            resolve(salvo);
        });
    });
}

/** Registrar (ou corrigir) um contato feito com o cliente. */
export async function formRelacionamento(org, contatos, { registro, tipoInicial, contatoId } = {}) {
    const op = await opcoesCrm();
    const hoje = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    const tipo0 = registro?.tipo || tipoInicial || 'Telefone';
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${registro ? 'Corrigir registro' : 'Registrar contato'}</h2>
            <p class="suave">${org.nome}</p>
            ${org.farol === 'Roxo' ? html`<div class="alerta-roxo">Farol <strong>ROXO</strong>: este cliente está marcado como <strong>não contatar</strong>.</div>` : ''}
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><span class="rotulo">Como foi</span>
                    <div class="tipos">${op.tipos.map(t => html`<label class="tipo"><input type="radio" name="tipo" value="${t}" ${t === tipo0 ? 'checked' : ''}><span>${t}</span></label>`)}</div></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="rl-data">Data</label><input id="rl-data" name="data" type="date" max="${hoje}" value="${registro?.data || hoje}"></div>
                    <div class="campo"><label for="rl-contato">Com quem</label>
                        <select id="rl-contato" name="contatoId"><option value="">—</option>
                            ${contatos.map(c => html`<option value="${c.id}" ${c.id === (registro?.contato?.id ?? contatoId) ? 'selected' : ''}>${c.nome}</option>`)}</select></div>
                </div>
                <div class="campo"><label for="rl-motivo">Motivo</label>
                    <select id="rl-motivo" name="motivo"><option value="">—</option>
                        ${op.motivos.map(m => html`<option ${m === registro?.motivo ? 'selected' : ''}>${m}</option>`)}</select></div>
                <div class="campo"><label for="rl-desc">O que foi conversado</label><textarea id="rl-desc" name="descricao" maxlength="2000" rows="4" required>${registro?.descricao || ''}</textarea></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">${registro ? 'Salvar' : 'Registrar'}</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        el.querySelector('#rl-desc').focus();
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = { tipo: d.tipo, data: d.data || null, motivo: d.motivo || null, descricao: d.descricao, contatoId: numOuNull(d.contatoId) };
            if (registro) await api.put('/api/relacionamentos/' + registro.id, corpo);
            else await api.post(`/api/organizacoes/${org.id}/relacionamentos`, corpo);
            fechar();
            aviso(registro ? 'Registro corrigido.' : 'Contato registrado.');
            resolve(true);
        });
    });
}

// ---------- campos da oportunidade conforme a personalização da empresa ----------
export { campoOp, tiposOp };

/** Vários campos lado a lado: a grade se ajusta a quantos sobraram visíveis. */
export const gradeDe = itens => (itens.length > 1 ? html`<div class="grade-${Math.min(itens.length, 3)} compacta">${itens}</div>` : itens);

/** Produto e Tipo (só os visíveis), com o rótulo da empresa. */
export function camposProdutoTipo(pre, { produto = '', tipo = '', produtos = [] } = {}) {
    const p = campoOp('produto'), t = campoOp('tipo');
    const tipos = tiposOp();
    return [
        p.visivel ? html`<div class="campo"><label for="${pre}-produto">${p.rotulo}</label>
            <input id="${pre}-produto" name="produto" maxlength="120" list="${pre}-produtos" value="${produto || ''}">
            <datalist id="${pre}-produtos">${produtos.map(x => html`<option>${x}</option>`)}</datalist></div>` : null,
        t.visivel ? html`<div class="campo"><label for="${pre}-tipo">${t.rotulo}</label>
            <select id="${pre}-tipo" name="tipo"><option value="">—</option>
                ${(tipo && !tipos.includes(tipo) ? [tipo, ...tipos] : tipos).map(x => html`<option ${x === tipo ? 'selected' : ''}>${x}</option>`)}</select></div>` : null,
    ].filter(Boolean);
}

/** Mensalidade, Instalação e Valor (só os visíveis). */
export function camposValores(pre, op) {
    return gradeDe(['mensalidade', 'instalacao', 'valor'].filter(k => campoOp(k).visivel).map(k => html`
        <div class="campo"><label for="${pre}-${k}">${campoOp(k).rotulo} (R$)</label>
            <input id="${pre}-${k}" name="${k}" inputmode="decimal" value="${valorParaInput(op?.[k])}" placeholder="0,00"></div>`));
}

/** Lê do formulário os campos fixos; os escondidos mantêm o que já havia (não apagam dado antigo). */
export function lerFixos(d, op) {
    const manter = (k, lido) => (campoOp(k).visivel ? lido : (op?.[k] ?? null));
    return {
        produto: manter('produto', d.produto), tipo: manter('tipo', d.tipo || null),
        mensalidade: manter('mensalidade', lerValor(d.mensalidade)), instalacao: manter('instalacao', lerValor(d.instalacao)),
        valor: lerValor(d.valor),
    };
}
export const seloLead = s => html`<span class="selo ${s === 'CONVERTIDO' ? 'verde' : s === 'DESCARTADO' ? 'cinza' : s === 'QUALIFICADO' ? 'azul' : s === 'NOVO' ? 'ambar' : ''}">${STATUS_LEAD[s]}</span>`;
export const cnpjFmt = d => (d && String(d).length === 14 ? String(d).replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : (d || ''));
export const MOTIVOS_PERDA = ['Preço', 'Escolheu concorrente', 'Sem orçamento', 'Sem resposta', 'Não era o momento', 'Produto não atende'];

export const seloStatus = s => s === 'GANHA' ? html`<span class="selo verde">Ganha</span>`
    : s === 'PERDIDA' ? html`<span class="selo vermelho">Perdida</span>` : html`<span class="selo">Aberta</span>`;

export const iniciais = nome => String(nome || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase();

// ---------- responsáveis ----------
let cacheEquipe = null;
export async function equipe() {
    if (!cacheEquipe) cacheEquipe = api.get('/api/usuarios/resumo').catch(e => { cacheEquipe = null; throw e; });
    return cacheEquipe;
}
export function esquecerEquipe() { cacheEquipe = null; }

export const gerencia = ctx => ctx.eu.usuario.papel !== 'VENDEDOR';

/** <select> de responsável (só para gestor/admin; vendedor é sempre o responsável). */
export async function campoResponsavel(ctx, atualId, rotulo = 'Responsável', rodizio = false) {
    if (!gerencia(ctx)) return html``;
    const lista = await equipe();
    const sel = rodizio && atualId == null ? '' : atualId ?? ctx.eu.usuario.id;
    return html`
        <div class="campo"><label for="f-resp">${rotulo}</label>
            <select id="f-resp" name="responsavelId">
                ${rodizio ? html`<option value="" selected>Rodízio automático (Configurações › Distribuição de leads)</option>` : ''}
                ${lista.map(u => html`<option value="${u.id}" ${u.id === sel ? 'selected' : ''}>${u.nome}</option>`)}
            </select>
        </div>`;
}

/** Nota do lead (0–100) como selo: verde a partir de 70, âmbar de 40 a 69, cinza abaixo. */
export function notaLead(n) {
    if (n == null) return html`<span class="suave">—</span>`;
    const cor = n >= 70 ? 'verde' : n >= 40 ? 'ambar' : 'cinza';
    return html`<span class="selo ${cor} nota" title="Nota ${n} de 100">${n}</span>`;
}

/** Filtro de responsável no topo das listas (gestor/admin). Chama aoMudar(id|null). */
export async function filtroResponsavel(ctx, atual, aoMudar) {
    if (!gerencia(ctx)) return { html: html``, ligar() { } };
    const lista = await equipe();
    return {
        html: html`
            <label class="filtro-inline"><span class="suave pequeno">Responsável</span>
                <select data-filtro-resp>
                    <option value="">Toda a equipe</option>
                    ${lista.map(u => html`<option value="${u.id}" ${String(u.id) === String(atual ?? '') ? 'selected' : ''}>${u.nome}</option>`)}
                </select>
            </label>`,
        ligar(el) {
            el.querySelector('[data-filtro-resp]')?.addEventListener('change', e => aoMudar(e.target.value || null));
        },
    };
}

// ---------- campo de busca (organização / contato) ----------
/**
 * Campo com busca no servidor. Gera um input visível + um hidden com o id.
 * tipo: 'organizacoes' | 'contatos'.
 */
export function campoBusca({ nome, tipo, rotulo, atual, dica }) {
    const idCampo = 'b-' + nome;
    return html`
        <div class="campo campo-busca" data-busca="${tipo}" data-nome="${nome}">
            <label for="${idCampo}">${rotulo}</label>
            <input id="${idCampo}" type="text" autocomplete="off" placeholder="Digite para buscar" value="${atual?.nome || ''}"
                   role="combobox" aria-expanded="false" aria-autocomplete="list">
            <input type="hidden" name="${nome}" value="${atual?.id || ''}">
            <div class="busca-lista" role="listbox" hidden></div>
            ${dica ? html`<div class="dica">${dica}</div>` : ''}
        </div>`;
}

export function ligarBuscas(raiz) {
    raiz.querySelectorAll('[data-busca]').forEach(caixa => {
        const input = caixa.querySelector('input[type=text]');
        const oculto = caixa.querySelector('input[type=hidden]');
        const lista = caixa.querySelector('.busca-lista');
        let timer, ultimo = 0, nomeEscolhido = input.value;

        const fechar = () => { lista.hidden = true; input.setAttribute('aria-expanded', 'false'); };
        const escolher = (id, nome) => {
            oculto.value = id; input.value = nome; nomeEscolhido = nome; fechar();
            caixa.dispatchEvent(new CustomEvent('escolheu', { detail: { id, nome }, bubbles: true }));
        };
        const buscar = async () => {
            const minha = ++ultimo;
            const r = await api.get(`/api/${caixa.dataset.busca}?q=${encodeURIComponent(input.value)}`).catch(() => null);
            if (minha !== ultimo || !r) return;
            const itens = r.itens.slice(0, 8);
            lista.innerHTML = itens.length
                ? itens.map(i => `<button type="button" role="option" data-id="${i.id}" data-nome="${esc(i.nome)}">${esc(i.nome)}${i.organizacao ? `<span class="suave pequeno"> · ${esc(i.organizacao.nome)}</span>` : ''}</button>`).join('')
                : '<div class="suave pequeno" style="padding:8px 12px">Nada encontrado.</div>';
            lista.hidden = false;
            input.setAttribute('aria-expanded', 'true');
        };
        input.addEventListener('input', () => {
            if (input.value.trim() === '') { oculto.value = ''; nomeEscolhido = ''; }
            clearTimeout(timer); timer = setTimeout(buscar, 200);
        });
        input.addEventListener('focus', () => { clearTimeout(timer); timer = setTimeout(buscar, 0); });
        input.addEventListener('keydown', e => {
            if (e.key === 'Escape' && !lista.hidden) { e.stopPropagation(); fechar(); }
            if (e.key === 'ArrowDown') { lista.querySelector('button')?.focus(); e.preventDefault(); }
        });
        lista.addEventListener('keydown', e => {
            const b = e.target.closest('button'); if (!b) return;
            if (e.key === 'ArrowDown') { (b.nextElementSibling || b).focus(); e.preventDefault(); }
            if (e.key === 'ArrowUp') { (b.previousElementSibling || input).focus(); e.preventDefault(); }
        });
        lista.addEventListener('mousedown', e => e.preventDefault());
        lista.addEventListener('click', e => {
            const b = e.target.closest('button[data-id]');
            if (b) escolher(b.dataset.id, b.dataset.nome);
        });
        // Saiu do campo sem escolher da lista: volta para o último escolhido.
        caixa.addEventListener('focusout', () => setTimeout(() => {
            if (caixa.contains(document.activeElement)) return;
            fechar();
            if (input.value !== nomeEscolhido) input.value = nomeEscolhido;
        }, 0));
    });
}

const numOuNull = v => (v === undefined || v === null || v === '' ? null : Number(v));

// ---------- formulários em modal ----------

/** Nova/editar oportunidade. Retorna a oportunidade salva (ou nada se cancelou). */
export async function formOportunidade(ctx, { op, etapas, inicial = {} } = {}) {
    if (!etapas) etapas = await api.get('/api/funil/etapas');
    const [resp, produtos, defs, nomesCampos] = await Promise.all([
        campoResponsavel(ctx, op?.responsavel?.id),
        api.get('/api/oportunidades/produtos').catch(() => []),
        camposDe('OPORTUNIDADE'),
        api.get('/api/funil/etapas/campos').catch(() => []),
    ]);
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${op ? 'Editar oportunidade' : 'Nova oportunidade'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="f-titulo">Título</label>
                    <input id="f-titulo" name="titulo" maxlength="160" required value="${op?.titulo || ''}" placeholder="Ex.: Plano anual - Padaria Central"></div>
                ${gradeDe(camposProdutoTipo('f', { produto: op?.produto || inicial.produto, tipo: op?.tipo, produtos }))}
                ${camposValores('f', op)}
                <div class="grade-2 compacta">
                    <div class="campo"><label for="f-prev">Previsão de fechamento</label>
                        <input id="f-prev" name="previsaoFechamento" type="date" value="${paraInputData(op?.previsaoFechamento)}"></div>
                    <div class="campo"><label for="f-cod">Código externo</label>
                        <input id="f-cod" name="codigoExterno" maxlength="80" value="${op?.codigoExterno || ''}" placeholder="id no outro CRM"></div>
                </div>
                <div class="campo"><label for="f-etapa">Etapa</label>
                    <select id="f-etapa" name="etapaId">
                        ${etapas.map(e => html`<option value="${e.id}" ${e.id === (inicial.etapaId ?? op?.etapa?.id) ? 'selected' : ''}>${e.nome}</option>`)}
                    </select><div class="dica aviso-exige" data-exige></div></div>
                ${campoBusca({ nome: 'organizacaoId', tipo: 'organizacoes', rotulo: 'Empresa', atual: op?.organizacao ?? inicial.organizacao })}
                ${campoBusca({ nome: 'contatoId', tipo: 'contatos', rotulo: 'Contato', atual: op?.contato ?? inicial.contato, dica: 'Sem empresa escolhida, usa a do contato.' })}
                ${htmlCampos(defs, op?.extras)}
                ${resp}
                <div class="campo"><label for="f-origem">Origem</label>
                    <input id="f-origem" name="origem" maxlength="60" list="origens" value="${op?.origem || ''}" placeholder="Ex.: Indicação, Site, Evento">
                    <datalist id="origens"><option>Indicação</option><option>Site</option><option>Prospecção ativa</option><option>Evento</option><option>Redes sociais</option><option>Cliente antigo</option></datalist></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">${op ? 'Salvar' : 'Criar oportunidade'}</button>
                </div>
            </form>`);
        ligarBuscas(el);
        // Campos obrigatórios para avançar até a etapa escolhida (os do servidor valem; aqui é só o aviso).
        const exige = () => {
            const sel = el.querySelector('#f-etapa');
            const alvo = etapas.find(e => String(e.id) === sel.value);
            const de = op ? (etapas.find(e => e.id === op.etapa.id)?.ordem ?? 0) : 0;
            const chaves = op && alvo && alvo.ordem <= de ? [] : [...new Set(etapas
                .filter(e => e.ordem > de && alvo && e.ordem <= alvo.ordem && (op || e.id === alvo.id))
                .flatMap(e => e.camposObrigatorios || []))];
            const nomes = chaves.map(k => (nomesCampos.find(c => c.chave === k)?.nome || k) + (k === 'itens' ? ' (na Proposta)' : ''));
            el.querySelector('[data-exige]').textContent = nomes.length && op ? 'Esta etapa exige: ' + nomes.join(', ') + '.' : '';
        };
        el.querySelector('#f-etapa').addEventListener('change', exige);
        exige();
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = {
                titulo: d.titulo, etapaId: numOuNull(d.etapaId),
                organizacaoId: numOuNull(d.organizacaoId), contatoId: numOuNull(d.contatoId),
                responsavelId: numOuNull(d.responsavelId), previsaoFechamento: d.previsaoFechamento || null, origem: d.origem,
                codigoExterno: d.codigoExterno, ...lerFixos(d, op),
                extras: lerCampos(el.querySelector('form'), defs),
            };
            const salvo = op ? await api.put('/api/oportunidades/' + op.id, corpo) : await api.post('/api/oportunidades', corpo);
            fechar();
            aviso(op ? 'Oportunidade salva.' : 'Oportunidade criada.');
            resolve(salvo);
        });
    });
}

export async function formOrganizacao(ctx, org) {
    const [resp, defs] = await Promise.all([campoResponsavel(ctx, org?.responsavel?.id), camposDe('CLIENTE')]);
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${org ? 'Editar cliente' : 'Cadastrar cliente'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="o-nome">Razão social</label><input id="o-nome" name="nome" maxlength="160" required value="${org?.nome || ''}"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="o-fant">Nome fantasia</label><input id="o-fant" name="nomeFantasia" maxlength="160" value="${org?.nomeFantasia || ''}"></div>
                    <div class="campo"><label for="o-doc">CNPJ</label><input id="o-doc" name="documento" maxlength="20" inputmode="numeric" value="${cnpjFmt(org?.documento)}"></div>
                </div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="o-sit">Situação</label>
                        <select id="o-sit" name="situacao">${Object.entries(SITUACAO).map(([k, n]) => html`<option value="${k}" ${k === (org?.situacao || 'PROSPECT') ? 'selected' : ''}>${n}</option>`)}</select></div>
                    <div class="campo"><label for="o-seg">Segmento</label><input id="o-seg" name="segmento" maxlength="80" list="o-segs" value="${org?.segmento || ''}">
                        <datalist id="o-segs"><option>Comércio</option><option>Indústria</option><option>Serviços</option><option>Saúde</option><option>Educação</option><option>Varejo</option><option>Setor público</option></datalist></div>
                </div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="o-tel">Telefone</label><input id="o-tel" name="telefone" type="tel" maxlength="30" value="${org?.telefone || ''}"></div>
                    <div class="campo"><label for="o-email">E-mail</label><input id="o-email" name="email" type="email" maxlength="160" value="${org?.email || ''}"></div>
                </div>
                <div class="campo"><label for="o-end">Endereço</label><input id="o-end" name="endereco" maxlength="300" value="${org?.endereco || ''}"></div>
                <div class="grade-3 compacta" style="grid-template-columns: minmax(0,3fr) minmax(0,1fr) minmax(0,3fr)">
                    <div class="campo"><label for="o-cidade">Cidade</label><input id="o-cidade" name="cidade" maxlength="80" value="${org?.cidade || ''}"></div>
                    <div class="campo"><label for="o-uf">UF</label><input id="o-uf" name="uf" maxlength="2" value="${org?.uf || ''}" style="text-transform:uppercase"></div>
                    <div class="campo"><label for="o-site">Site</label><input id="o-site" name="site" maxlength="160" value="${org?.site || ''}"></div>
                </div>
                ${htmlCampos(defs, org?.extras)}
                ${resp}
                <div class="campo"><label for="o-obs">Observações</label><textarea id="o-obs" name="observacoes" maxlength="2000" rows="3">${org?.observacoes || ''}</textarea></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = { ...d, responsavelId: numOuNull(d.responsavelId), extras: lerCampos(el.querySelector('form'), defs) };
            const salvo = org ? await api.put('/api/organizacoes/' + org.id, corpo) : await api.post('/api/organizacoes', corpo);
            fechar();
            aviso('Cliente salvo.');
            resolve(salvo);
        });
    });
}

export async function formContato(ctx, contato, inicial = {}) {
    const [resp, defs] = await Promise.all([campoResponsavel(ctx, contato?.responsavel?.id), camposDe('CONTATO')]);
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${contato ? 'Editar contato' : 'Novo contato'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="c-nome">Nome</label><input id="c-nome" name="nome" maxlength="120" required value="${contato?.nome || ''}"></div>
                ${campoBusca({ nome: 'organizacaoId', tipo: 'organizacoes', rotulo: 'Cliente (empresa)', atual: contato?.organizacao ?? inicial.organizacao })}
                <div class="grade-2 compacta">
                    <div class="campo"><label for="c-cargo">Cargo</label><input id="c-cargo" name="cargo" maxlength="80" value="${contato?.cargo || ''}"></div>
                    <div class="campo"><label for="c-dep">Departamento</label><input id="c-dep" name="departamento" maxlength="80" list="c-deps" value="${contato?.departamento || ''}">
                        <datalist id="c-deps"><option>Diretoria</option><option>Financeiro</option><option>Compras</option><option>TI</option><option>Comercial</option><option>Administrativo</option></datalist></div>
                </div>
                <div class="grade-3 compacta">
                    <div class="campo"><label for="c-cel">Celular</label><input id="c-cel" name="celular" type="tel" maxlength="30" value="${contato?.celular || ''}"></div>
                    <div class="campo"><label for="c-tel">Telefone fixo</label><input id="c-tel" name="telefone" type="tel" maxlength="30" value="${contato?.telefone || ''}"></div>
                    <div class="campo"><label for="c-ramal">Ramal</label><input id="c-ramal" name="ramal" maxlength="10" value="${contato?.ramal || ''}"></div>
                </div>
                <div class="campo"><label for="c-email">E-mail</label><input id="c-email" name="email" type="email" maxlength="160" value="${contato?.email || ''}"></div>
                <div class="campo"><span class="rotulo">Papéis na empresa</span>
                    <div class="tipos">
                        ${[['papelLegal', 'Legal (assina)'], ['papelCobranca', 'Cobrança'], ['papelAutorizacao', 'Autorização'], ['papelInstalacao', 'Instalação']].map(([k, n]) => html`
                            <label class="tipo"><input type="checkbox" name="${k}" value="true" ${contato?.[k] ? 'checked' : ''}><span>${n}</span></label>`)}
                    </div></div>
                ${htmlCampos(defs, contato?.extras)}
                ${resp}
                <div class="campo"><label for="c-obs">Observações</label><textarea id="c-obs" name="observacoes" maxlength="2000" rows="3">${contato?.observacoes || ''}</textarea></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        ligarBuscas(el);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = {
                ...d, organizacaoId: numOuNull(d.organizacaoId), responsavelId: numOuNull(d.responsavelId),
                papelLegal: d.papelLegal === 'true', papelCobranca: d.papelCobranca === 'true',
                papelAutorizacao: d.papelAutorizacao === 'true', papelInstalacao: d.papelInstalacao === 'true',
                extras: lerCampos(el.querySelector('form'), defs),
            };
            const salvo = contato ? await api.put('/api/contatos/' + contato.id, corpo) : await api.post('/api/contatos', corpo);
            fechar();
            aviso('Contato salvo.');
            resolve(salvo);
        });
    });
}

/**
 * Nova/editar atividade. vinculo = { oportunidadeId?, contatoId?, organizacaoId?, rotulo? } fixa o vínculo.
 * tipoInicial: 'TAREFA' | 'LIGACAO' | 'NOTA' ...
 */
export async function formAtividade(ctx, { atividade, vinculo = {}, tipoInicial = 'TAREFA', prazoInicial } = {}) {
    const resp = await campoResponsavel(ctx, atividade?.responsavel?.id);
    const tipo0 = atividade?.tipo || tipoInicial;
    const amanha9 = (() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d; })();
    // prazoInicial: "2026-12-10T09:00" (quando a atividade nasce de um dia do calendário).
    const prazoPadrao = atividade ? paraInputDataHora(atividade.prazo)
        : prazoInicial ? prazoInicial
        : (tipo0 === 'NOTA' || tipo0 === 'LIGACAO') ? '' : paraInputDataHora(new Date(amanha9.getTime() - amanha9.getTimezoneOffset() * 60000).toISOString());
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${atividade ? 'Editar atividade' : 'Nova atividade'}</h2>
            ${vinculo.rotulo ? html`<p class="suave pequeno" style="margin-top:-4px">${vinculo.rotulo}</p>` : ''}
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><span class="rotulo">Tipo</span>
                    <div class="tipos" role="radiogroup" aria-label="Tipo">
                        ${Object.entries(TIPO_ATIVIDADE).map(([v, n]) => html`
                            <label class="tipo"><input type="radio" name="tipo" value="${v}" ${v === tipo0 ? 'checked' : ''}><span>${n}</span></label>`)}
                    </div>
                </div>
                <div class="so-ligacao grade-2 compacta">
                    <div class="campo"><label for="a-res">Resultado da ligação</label>
                        <select id="a-res" name="resultadoLigacao">
                            <option value="">Ainda vou ligar (agendar)</option>
                            ${Object.entries(RESULTADO_LIGACAO).map(([v, n]) => html`<option value="${v}" ${v === atividade?.resultadoLigacao ? 'selected' : ''}>${n}</option>`)}
                        </select></div>
                    <div class="campo"><label for="a-dur">Duração (min)</label>
                        <input id="a-dur" name="duracaoMin" type="number" min="0" max="1440" value="${atividade?.duracaoMin ?? ''}"></div>
                </div>
                <div class="campo"><label for="a-titulo">Título <span class="suave">(opcional)</span></label>
                    <input id="a-titulo" name="titulo" maxlength="160" value="${atividade?.titulo || ''}"></div>
                <div class="campo"><label for="a-desc">Descrição</label>
                    <textarea id="a-desc" name="descricao" maxlength="4000" rows="3">${atividade?.descricao || ''}</textarea></div>
                <div class="campo nao-nota"><label for="a-prazo">Prazo</label>
                    <input id="a-prazo" name="prazo" type="datetime-local" value="${prazoPadrao}">
                    <div class="dica">Com prazo e sem resultado, fica na lista de pendências.</div></div>
                ${vinculo.oportunidadeId || vinculo.contatoId || vinculo.organizacaoId || atividade ? '' : html`
                    ${campoBusca({ nome: 'contatoId', tipo: 'contatos', rotulo: 'Contato (opcional)' })}`}
                ${resp}
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        ligarBuscas(el);
        const form = el.querySelector('form');
        const ajustar = () => {
            const t = form.querySelector('input[name=tipo]:checked')?.value;
            el.querySelector('.so-ligacao').style.display = t === 'LIGACAO' ? '' : 'none';
            el.querySelector('.nao-nota').style.display = t === 'NOTA' ? 'none' : '';
        };
        form.addEventListener('change', ajustar);
        ajustar();
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(form, async d => {
            const corpo = {
                tipo: d.tipo, titulo: d.titulo, descricao: d.descricao,
                prazo: d.tipo === 'NOTA' || !d.prazo ? null : d.prazo + (d.prazo.length === 16 ? ':00' : ''),
                resultadoLigacao: d.tipo === 'LIGACAO' && d.resultadoLigacao ? d.resultadoLigacao : null,
                duracaoMin: d.tipo === 'LIGACAO' ? numOuNull(d.duracaoMin) : null,
                responsavelId: numOuNull(d.responsavelId),
                oportunidadeId: vinculo.oportunidadeId ?? atividade?.oportunidade?.id ?? null,
                contatoId: vinculo.contatoId ?? atividade?.contato?.id ?? numOuNull(d.contatoId),
                organizacaoId: vinculo.organizacaoId ?? atividade?.organizacao?.id ?? null,
            };
            if (atividade) corpo.concluida = atividade.concluida;
            const salvo = atividade ? await api.put('/api/atividades/' + atividade.id, corpo) : await api.post('/api/atividades', corpo);
            fechar();
            aviso('Atividade salva.');
            resolve(salvo);
        });
    });
}

/** Novo/editar lead. Retorna o lead salvo (ou null). Lead existente ganha "Gerar oportunidade" e "Excluir". */
export async function formLead(ctx, lead) {
    // Lead novo criado pela gestão pode ir para o rodízio, se houver regra ativa.
    const rodizio = !lead && gerencia(ctx)
        && (await api.get('/api/distribuicao').catch(() => [])).some(r => r.ativo);
    const [resp, opcoes, defs] = await Promise.all([
        campoResponsavel(ctx, lead?.responsavel?.id, 'Responsável', rodizio),
        api.get('/api/leads/opcoes').catch(() => ({ interesses: [], campanhas: [] })),
        camposDe('LEAD'),
    ]);
    const convertido = lead?.status === 'CONVERTIDO';
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${lead ? 'Lead' : 'Novo lead'}</h2>
            ${convertido ? html`<p class="pequeno">Convertido em oportunidade. <a href="#/oportunidade/${lead.oportunidadeId}" data-fechar>Abrir oportunidade</a></p>` : ''}
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="l-razao">Razão social</label><input id="l-razao" name="razaoSocial" maxlength="160" required value="${lead?.razaoSocial || ''}"></div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="l-cnpj">CNPJ</label><input id="l-cnpj" name="cnpj" maxlength="20" inputmode="numeric" value="${cnpjFmt(lead?.cnpj)}"></div>
                    <div class="campo"><label for="l-interesse">Interesse</label><input id="l-interesse" name="interesse" maxlength="120" list="l-interesses" value="${lead?.interesse || ''}" placeholder="Produto de interesse">
                        <datalist id="l-interesses">${opcoes.interesses.map(i => html`<option>${i}</option>`)}</datalist></div>
                </div>
                <div class="grade-3 compacta">
                    <div class="campo"><label for="l-contato">Contato</label><input id="l-contato" name="contatoNome" maxlength="120" value="${lead?.contatoNome || ''}"></div>
                    <div class="campo"><label for="l-tel">Telefone</label><input id="l-tel" name="telefone" type="tel" maxlength="30" value="${lead?.telefone || ''}"></div>
                    <div class="campo"><label for="l-email">E-mail</label><input id="l-email" name="email" type="email" maxlength="160" value="${lead?.email || ''}"></div>
                </div>
                <div class="grade-3 compacta">
                    <div class="campo"><label for="l-status">Status</label>
                        <select id="l-status" name="status" ${convertido ? 'disabled' : ''}>
                            ${Object.entries(STATUS_LEAD).filter(([k]) => k !== 'CONVERTIDO' || convertido).map(([k, n]) => html`<option value="${k}" ${k === (lead?.status || 'NOVO') ? 'selected' : ''}>${n}</option>`)}
                        </select></div>
                    <div class="campo"><label for="l-camp">Campanha</label><input id="l-camp" name="campanha" maxlength="80" list="l-campanhas" value="${lead?.campanha || ''}">
                        <datalist id="l-campanhas">${opcoes.campanhas.map(c => html`<option>${c}</option>`)}</datalist></div>
                    <div class="campo"><label for="l-origem">Origem</label><input id="l-origem" name="origem" maxlength="60" list="origens" value="${lead?.origem || ''}">
                        <datalist id="origens"><option>Site</option><option>Indicação</option><option>Redes sociais</option><option>Evento</option><option>Prospecção ativa</option><option>Importação</option></datalist></div>
                </div>
                <div class="grade-2 compacta">
                    <div class="campo"><label for="l-cod">Código externo</label><input id="l-cod" name="codigoExterno" maxlength="80" value="${lead?.codigoExterno || ''}" placeholder="id no outro CRM"></div>
                    <div>${resp}</div>
                </div>
                ${htmlCampos(defs, lead?.extras)}
                <div class="campo"><label for="l-obs">Observações</label><textarea id="l-obs" name="observacoes" maxlength="2000" rows="2">${lead?.observacoes || ''}</textarea></div>
                <div class="botoes" style="justify-content:space-between;flex-wrap:wrap">
                    <div style="display:flex;gap:8px">
                        ${lead && !convertido ? html`<button class="botao secundario" type="button" data-converter>Gerar oportunidade</button>
                            <button class="botao perigo" type="button" data-excluir>Excluir</button>` : ''}
                    </div>
                    <div style="display:flex;gap:8px">
                        <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                        <button class="botao" type="submit">Salvar</button>
                    </div>
                </div>
            </form>`);
        el.querySelectorAll('[data-fechar]').forEach(b => b.addEventListener('click', () => resolve(null)));
        el.querySelector('[data-converter]')?.addEventListener('click', async () => {
            fechar();
            const op = await formConverter(lead);
            resolve(op ? { convertido: op } : null);
        });
        el.querySelector('[data-excluir]')?.addEventListener('click', async () => {
            fechar();
            if (!await confirmar('Excluir lead', `Excluir "${lead.razaoSocial}"?`, 'Excluir', true)) return resolve(null);
            try { await api.del('/api/leads/' + lead.id); aviso('Lead excluído.'); resolve({ excluido: true }); }
            catch (e) { aviso(e.message, 'erro'); resolve(null); }
        });
        aoEnviar(el.querySelector('form'), async d => {
            const corpo = { ...d, responsavelId: numOuNull(d.responsavelId), extras: lerCampos(el.querySelector('form'), defs) };
            if (convertido) delete corpo.status;
            const salvo = lead ? await api.put('/api/leads/' + lead.id, corpo) : await api.post('/api/leads', corpo);
            fechar();
            aviso('Lead salvo.');
            resolve(salvo);
        });
    });
}

/** Gera a oportunidade a partir do lead (empresa, contato e oportunidade de uma vez). */
export async function formConverter(lead) {
    const etapas = await api.get('/api/funil/etapas');
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Gerar oportunidade</h2>
            <p class="suave">${lead.razaoSocial}${lead.interesse ? ' · ' + lead.interesse : ''}</p>
            <p class="pequeno">A empresa é achada pelo CNPJ (ou cadastrada), ${lead.contatoNome ? html`o contato <strong>${lead.contatoNome}</strong> é cadastrado` : 'sem contato'} e o lead fica como <strong>Convertido</strong>.</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                ${gradeDe([html`<div class="campo"><label for="cv-etapa">Etapa</label>
                        <select id="cv-etapa" name="etapaId">${etapas.map(e => html`<option value="${e.id}">${e.nome}</option>`)}</select></div>`,
                    ...camposProdutoTipo('cv').slice(campoOp('produto').visivel ? 1 : 0)])}
                ${camposValores('cv')}
                <div class="campo"><label for="cv-prev">Previsão de fechamento</label><input id="cv-prev" name="previsaoFechamento" type="date"></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Gerar oportunidade</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            const op = await api.post(`/api/leads/${lead.id}/converter`, {
                etapaId: numOuNull(d.etapaId), tipo: d.tipo || null, previsaoFechamento: d.previsaoFechamento || null,
                valor: lerValor(d.valor), mensalidade: lerValor(d.mensalidade), instalacao: lerValor(d.instalacao),
            });
            fechar();
            aviso('Oportunidade gerada.');
            resolve(op);
        });
    });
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
        ['responsavel', 'E-mail do usuário', 'Vendedor dono do lead.'],
        ['observacoes', 'Texto', ''],
    ],
    oportunidades: [
        ['codigoExterno', 'Texto', 'Id da oportunidade no outro CRM. Chave para atualizar sem duplicar.'],
        ['titulo', 'Texto', 'Obrigatório.'],
        ['empresa / cnpj', 'Texto', 'A empresa é achada pelo CNPJ ou cadastrada.'],
        ['produto', 'Texto', ''],
        ['tipo', 'Texto', 'Nova venda, Upgrade, Renovação...'],
        ['etapa', 'Nome da etapa', 'Uma das etapas do funil.'],
        ['status', 'ABERTA, GANHA, PERDIDA', ''],
        ['mensalidade', 'Número', ''],
        ['instalacao', 'Número', ''],
        ['valor', 'Número', 'Valor total.'],
        ['previsaoFechamento', 'Data (AAAA-MM-DD)', ''],
        ['responsavel', 'E-mail do usuário', ''],
    ],
};

/** Importação de planilha CSV (leads ou oportunidades). Resolve true se algo foi gravado. */
export function formImportar(qual) {
    const nome = qual === 'leads' ? 'leads' : 'oportunidades';
    return new Promise(resolve => {
        let gravou = false;
        const { el, fechar } = modal(html`
            <h2>Importar ${nome}</h2>
            <p class="suave pequeno">Planilha em <strong>CSV</strong> (no Excel: Arquivo &gt; Salvar como &gt; CSV). A primeira linha tem os títulos das colunas.
                Registro com o mesmo <strong>código externo</strong> é atualizado, não duplicado.</p>
            <p class="pequeno"><button class="link" type="button" data-modelo>Baixar planilha modelo</button> ·
                <button class="link" type="button" data-campos>Ver os campos</button></p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="imp-arq">Arquivo .csv</label><input id="imp-arq" name="arquivo" type="file" accept=".csv,text/csv" required></div>
                <div data-resultado></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-sair-imp>Fechar</button>
                    <button class="botao" type="submit">Importar</button>
                </div>
            </form>`);
        const fim = () => { fechar(); resolve(gravou); };
        el.querySelector('[data-sair-imp]').addEventListener('click', fim);
        el.querySelector('[data-modelo]').addEventListener('click', () =>
            api.baixar('/api/importacao/modelo/' + nome, `modelo-${nome}.csv`).catch(e => aviso(e.message, 'erro')));
        el.querySelector('[data-campos]').addEventListener('click', () => mostrarLayout(nome));
        aoEnviar(el.querySelector('form'), async () => {
            const arq = el.querySelector('#imp-arq').files[0];
            if (!arq) throw new Error('Escolha o arquivo.');
            const r = await api.enviarArquivo('/api/importacao/' + nome, arq);
            gravou = gravou || r.criados + r.atualizados > 0;
            montar(el.querySelector('[data-resultado]'), html`
                <div class="resultado-importacao">
                    <div class="indicadores tres" style="margin-bottom:12px">
                        <div class="cartao indicador"><div class="rotulo-ind">Criados</div><div class="valor">${r.criados}</div></div>
                        <div class="cartao indicador"><div class="rotulo-ind">Atualizados</div><div class="valor">${r.atualizados}</div></div>
                        <div class="cartao indicador"><div class="rotulo-ind">Com erro</div><div class="valor">${r.erros}</div></div>
                    </div>
                    ${r.colunasIgnoradas.length ? html`<p class="pequeno suave">Colunas não reconhecidas (ignoradas): ${r.colunasIgnoradas.join(', ')}</p>` : ''}
                    ${r.erros ? html`<div class="tabela-rolagem" style="max-height:220px;overflow:auto"><table>
                        <thead><tr><th>Linha</th><th>Código</th><th>Erro</th></tr></thead>
                        <tbody>${r.itens.filter(i => i.acao === 'ERRO').map(i => html`<tr><td>${i.linha}</td><td>${i.codigoExterno || '—'}</td><td>${i.erro}</td></tr>`)}</tbody>
                    </table></div>` : ''}
                </div>`);
            el.querySelector('#imp-arq').value = '';
            aviso(`Importação: ${r.criados} criado(s), ${r.atualizados} atualizado(s), ${r.erros} com erro.`, r.erros ? 'erro' : 'ok');
        });
        // Esc/clique fora fecham o modal sem passar por "Fechar": avisa quem chamou do mesmo jeito.
        new MutationObserver((_, obs) => { if (!el.isConnected) { obs.disconnect(); resolve(gravou); } })
            .observe(document.body, { childList: true });
    });
}

export function mostrarLayout(qual) {
    const titulo = qual === 'leads' ? 'Leads' : 'Oportunidades';
    modal(html`
        <h2>Campos da tabela de ${titulo}</h2>
        <p class="suave pequeno">É esta tabela que uma integração com outro CRM (ou uma planilha importada) precisa preencher.</p>
        <div class="tabela-rolagem"><table>
            <thead><tr><th>Campo</th><th>Formato</th><th>Observação</th></tr></thead>
            <tbody>${LAYOUT_INTEGRACAO[qual].map(([c, f, o]) => html`<tr><td><code>${c}</code></td><td class="pequeno">${f}</td><td class="pequeno suave">${o}</td></tr>`)}</tbody>
        </table></div>
        <div class="botoes"><button class="botao" type="button" data-fechar>Fechar</button></div>`);
}

/** Marca como perdida: motivo da lista da empresa (Configurações › Motivos de perda) + detalhe livre. */
export async function formPerder(op) {
    const motivos = await api.get('/api/motivos-perda').catch(() => []);
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>Marcar como perdida</h2>
            <p class="suave">${op.titulo}</p>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="p-motivo">Motivo da perda</label>
                    ${motivos.length ? html`<select id="p-motivo" name="motivo" required><option value="">Escolha…</option>
                        ${motivos.map(m => html`<option>${m.nome}</option>`)}</select>`
                    : html`<input id="p-motivo" name="motivo" maxlength="200" list="motivos" required>
                        <datalist id="motivos">${MOTIVOS_PERDA.map(m => html`<option>${m}</option>`)}</datalist>`}
                    <div class="dica">Os motivos aparecem no relatório de vendas.</div></div>
                <div class="campo"><label for="p-detalhe">Detalhe (opcional)</label>
                    <textarea id="p-detalhe" name="detalhe" maxlength="500" rows="2" placeholder="Ex.: fechou com a Concorrente X por R$ 900/mês"></textarea></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao perigo" type="submit">Marcar como perdida</button>
                </div>
            </form>`);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(null));
        aoEnviar(el.querySelector('form'), async d => {
            if (!d.motivo) throw new Error('Escolha o motivo da perda.');
            const salvo = await api.post(`/api/oportunidades/${op.id}/perder`, { motivo: d.motivo, detalhe: d.detalhe });
            fechar();
            resolve(salvo);
        });
    });
}

/** Lista de atividades (usada na ficha da oportunidade, contato e organização). */
export function listaAtividades(atividades, { vazio = 'Nenhuma atividade.' } = {}) {
    if (!atividades.length) return html`<p class="suave">${vazio}</p>`;
    return html`<ul class="atividades">${atividades.map(a => itemAtividade(a))}</ul>`;
}

export function itemAtividade(a, { mostrarVinculo = false } = {}) {
    const registro = a.tipo === 'NOTA' || (a.tipo === 'LIGACAO' && a.resultadoLigacao);
    return html`
        <li class="atividade ${a.concluida ? 'feita' : ''} ${registro ? 'registro' : ''}" data-atividade="${a.id}">
            ${registro ? html`<span class="marcador" aria-hidden="true"></span>`
                : html`<input type="checkbox" class="check" data-concluir="${a.id}" ${a.concluida ? 'checked' : ''} aria-label="Concluir ${a.titulo}">`}
            <div class="corpo">
                <div><span class="tipo-tag">${TIPO_ATIVIDADE[a.tipo]}</span> <strong>${a.titulo}</strong></div>
                ${a.descricao ? html`<div class="descricao">${a.descricao}</div>` : ''}
                <div class="meta">
                    ${registro ? html`<span>${quando(a.concluidaEm || a.criadoEm)}</span>`
                        : a.concluida ? html`<span>Feita ${quando(a.concluidaEm)}</span>`
                        : html`<span class="${a.atrasada ? 'atrasada' : ''}">${a.atrasada ? 'Atrasada · ' : ''}${quando(a.prazo)}</span>`}
                    ${a.duracaoMin ? html`<span>${a.duracaoMin} min</span>` : ''}
                    <span>${a.responsavel.nome}</span>
                    ${mostrarVinculo && a.oportunidade ? html`<a href="#/oportunidade/${a.oportunidade.id}">${a.oportunidade.nome}</a>` : ''}
                    ${mostrarVinculo && !a.oportunidade && a.contato ? html`<a href="#/contato/${a.contato.id}">${a.contato.nome}</a>` : ''}
                    ${mostrarVinculo && !a.oportunidade && !a.contato && a.organizacao ? html`<a href="#/organizacao/${a.organizacao.id}">${a.organizacao.nome}</a>` : ''}
                </div>
            </div>
            <button class="botao secundario mini" type="button" data-editar-atividade="${a.id}">Editar</button>
        </li>`;
}

/** Liga os checkboxes "concluir" e os botões "editar" de uma lista de atividades. */
export function ligarAtividades(raiz, ctx, atividades, aoMudar) {
    raiz.querySelectorAll('[data-concluir]').forEach(cb => cb.addEventListener('change', async () => {
        cb.disabled = true;
        try {
            await api.post(`/api/atividades/${cb.dataset.concluir}/concluir`, { concluida: cb.checked });
            aviso(cb.checked ? 'Atividade concluída.' : 'Atividade reaberta.');
            aoMudar();
        } catch (e) { aviso(e.message, 'erro'); cb.checked = !cb.checked; cb.disabled = false; }
    }));
    raiz.querySelectorAll('[data-editar-atividade]').forEach(b => b.addEventListener('click', async () => {
        const a = atividades.find(x => String(x.id) === b.dataset.editarAtividade);
        const r = await formAtividade(ctx, { atividade: a });
        if (r) aoMudar();
    }));
}

/** Confirmação simples. */
export function confirmar(titulo, texto, botao = 'Confirmar', perigo = false) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${titulo}</h2><p>${texto}</p>
            <div class="botoes">
                <button class="botao secundario" type="button" data-nao>Cancelar</button>
                <button class="botao ${perigo ? 'perigo' : ''}" type="button" data-sim>${botao}</button>
            </div>`);
        el.querySelector('[data-nao]').addEventListener('click', () => { fechar(); resolve(false); });
        el.querySelector('[data-sim]').addEventListener('click', () => { fechar(); resolve(true); });
    });
}

/**
 * Barras horizontais de uma série só (cor única da marca, sem legenda). Cada item:
 * { rotulo, valor (número que define o comprimento), texto (rótulo à direita), href?, dica? }.
 */
export function barras(itens, { vazio = 'Sem dados no período.' } = {}) {
    if (!itens.length || itens.every(i => !Number(i.valor))) return html`<p class="suave">${vazio}</p>`;
    const max = Math.max(...itens.map(i => Number(i.valor)), 0);
    return html`<div class="barras" role="list">${itens.map(i => {
        const largura = max ? Math.max(Number(i.valor) ? 1 : 0, Math.round(100 * Number(i.valor) / max)) : 0;
        const corpo = html`
            <span class="barra-rotulo">${i.rotulo}</span>
            <span class="trilho"><span class="preenchido" style="display:block;width:${largura}%"></span></span>
            <span class="rotulo-barra">${i.texto}</span>`;
        return i.href
            ? html`<a class="barra-linha" role="listitem" href="${i.href}" title="${i.dica || ''}">${corpo}</a>`
            : html`<div class="barra-linha" role="listitem" title="${i.dica || ''}">${corpo}</div>`;
    })}</div>`;
}

/** Paginação simples "Anterior / Próxima". */
export function paginacao(p) {
    if (p.totalPaginas <= 1) return html``;
    return html`
        <div class="paginacao">
            <button class="botao secundario mini" type="button" data-pagina="${p.pagina - 1}" ${p.pagina === 0 ? 'disabled' : ''}>Anterior</button>
            <span class="suave pequeno">Página ${p.pagina + 1} de ${p.totalPaginas}</span>
            <button class="botao secundario mini" type="button" data-pagina="${p.pagina + 1}" ${p.pagina + 1 >= p.totalPaginas ? 'disabled' : ''}>Próxima</button>
        </div>`;
}
