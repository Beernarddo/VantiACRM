// Configurações > Automações (admin e gestor): regras que agem sozinhas. Criam tarefa, trocam o
// responsável, mudam a etapa ou deixam um e-mail/WhatsApp pronto a partir de um modelo.
import { api } from '../api.js';
import { html, montar, modal, aoEnviar, aviso } from '../ui.js';
import { confirmar, equipe } from '../comum.js';

const TIPOS = {
    LEAD_PARADO: { nome: 'Lead parado', ajuda: 'Lead novo ou em contato sem nenhuma atualização há X dias.', dias: true, titulo: 'Retomar contato com {lead}', acoes: ['TAREFA'] },
    OPORTUNIDADE_PARADA: { nome: 'Oportunidade parada', ajuda: 'Oportunidade aberta sem atualização há X dias.', dias: true, titulo: 'Follow-up: {oportunidade}', acoes: ['TAREFA'] },
    FORA_PERIODICIDADE: { nome: 'Cliente fora da periodicidade', ajuda: 'Cliente ativo que passou do prazo de contato definido no pós-venda.', titulo: 'Contato de relacionamento: {cliente}', acoes: ['TAREFA'] },
    VENDA_GANHA: { nome: 'Venda ganha', ajuda: 'Assim que a oportunidade é ganha (implantação, boas-vindas, pós-venda).', titulo: 'Implantação: {cliente}', acoes: ['TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
    ENTROU_ETAPA: { nome: 'Entrou na etapa', ajuda: 'Quando a oportunidade é criada ou movida para a etapa escolhida.', etapa: true, titulo: 'Follow-up da proposta: {oportunidade}', acoes: ['TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
    CAMPO_PREENCHIDO: { nome: 'Campo preenchido', ajuda: 'Quando um campo da oportunidade, que estava vazio, é preenchido (ex.: "Itens da proposta" → mover para Proposta).', campo: true, titulo: 'Próximo passo: {oportunidade}', acoes: ['ETAPA', 'TAREFA', 'RESPONSAVEL', 'MENSAGEM'] },
};
const ACOES = {
    TAREFA: 'Criar tarefa para o responsável',
    RESPONSAVEL: 'Trocar o responsável',
    ETAPA: 'Mover para outra etapa',
    MENSAGEM: 'Deixar e-mail/WhatsApp pronto (modelo)',
};

const descrever = (a, x) => {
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
};

export async function tela(el, ctx) {
    const [lista, etapas, campos, modelos, usuarios] = await Promise.all([api.get('/api/automacoes'), api.get('/api/funil/etapas'),
        api.get('/api/funil/etapas/campos'), api.get('/api/modelos').catch(() => []), equipe().catch(() => [])]);
    const x = { etapas, campos, modelos, usuarios };
    montar(el, html`
        <div class="cabecalho" style="margin-bottom:12px">
            <p class="suave" style="margin:0">Cada regra age <strong>uma vez</strong> por oportunidade (ou lead/cliente): cria tarefa, troca o responsável,
                muda a etapa ou deixa uma mensagem pronta. As regras de tempo rodam a cada hora.</p>
            <div class="acoes-ficha">
                <button class="botao secundario" type="button" data-rodar>Rodar agora</button>
                <button class="botao" type="button" data-novo>Nova automação</button>
            </div>
        </div>
        <section class="cartao">
            ${lista.length ? html`<ul class="atividades">${lista.map(a => html`
                <li class="atividade ${a.ativo ? '' : 'inativo'}"><div class="corpo">
                    <strong>${TIPOS[a.tipo].nome}</strong> <span class="selo">${ACOES[a.acao || 'TAREFA'].split(' (')[0]}</span>
                    ${a.ativo ? html`<span class="selo verde">ativa</span>` : html`<span class="selo cinza">pausada</span>`}
                    <div class="suave pequeno">${descrever(a, x)}</div></div>
                    <button class="botao secundario mini" type="button" data-pausar="${a.id}">${a.ativo ? 'Pausar' : 'Ativar'}</button>
                    <button class="botao secundario mini" type="button" data-editar="${a.id}">Editar</button>
                    <button class="botao perigo mini" type="button" data-remover="${a.id}">Remover</button></li>`)}</ul>`
                : html`<div class="vazio"><strong>Nenhuma automação</strong>Sugestões: "Lead parado há 3 dias", "Venda ganha → passar para o pós-venda"
                    e "Preencheu Itens da proposta → mover para Proposta".</div>`}
        </section>`);

    const recarregar = () => tela(el, ctx);
    const achar = id => lista.find(a => String(a.id) === id);
    el.querySelector('[data-novo]').addEventListener('click', async () => { if (await formAutomacao(x)) recarregar(); });
    el.querySelector('[data-rodar]').addEventListener('click', async e => {
        e.target.disabled = true;
        try { const r = await api.post('/api/automacoes/rodar'); aviso(r.criadas ? `${r.criadas} tarefa(s) criada(s).` : 'Nada novo para criar agora.'); }
        catch (err) { aviso(err.message, 'erro'); }
        finally { e.target.disabled = false; }
    });
    el.querySelectorAll('[data-editar]').forEach(b => b.addEventListener('click', async () => { if (await formAutomacao(x, achar(b.dataset.editar))) recarregar(); }));
    el.querySelectorAll('[data-pausar]').forEach(b => b.addEventListener('click', async () => {
        const a = achar(b.dataset.pausar);
        try { await api.put('/api/automacoes/' + a.id, { ...a, ativo: !a.ativo }); recarregar(); } catch (e) { aviso(e.message, 'erro'); }
    }));
    el.querySelectorAll('[data-remover]').forEach(b => b.addEventListener('click', async () => {
        if (!await confirmar('Remover automação', 'O que ela já fez (tarefas, trocas) continua como está.', 'Remover', true)) return;
        try { await api.del('/api/automacoes/' + b.dataset.remover); aviso('Automação removida.'); recarregar(); } catch (e) { aviso(e.message, 'erro'); }
    }));
}

function formAutomacao({ etapas, campos, modelos, usuarios }, a) {
    return new Promise(resolve => {
        const { el, fechar } = modal(html`
            <h2>${a ? 'Editar automação' : 'Nova automação'}</h2>
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="au-tipo">Quando</label>
                    <select id="au-tipo" name="tipo" ${a ? 'disabled' : ''}>${Object.entries(TIPOS).map(([k, t]) => html`<option value="${k}" ${k === a?.tipo ? 'selected' : ''}>${t.nome}</option>`)}</select>
                    <div class="dica" data-ajuda></div></div>
                <div class="campo" data-so="dias"><label for="au-dias">Dias parado</label><input id="au-dias" name="dias" type="number" min="1" max="365" value="${a?.dias ?? 3}"></div>
                <div class="campo" data-so="etapa"><label for="au-etapa">Etapa</label><select id="au-etapa" name="etapaId">
                    ${etapas.map(e => html`<option value="${e.id}" ${e.id === a?.etapaId ? 'selected' : ''}>${e.nome}</option>`)}</select></div>
                <div class="campo" data-so="campo"><label for="au-campo">Campo</label><select id="au-campo" name="campo">
                    ${campos.map(c => html`<option value="${c.chave}" ${c.chave === a?.campo ? 'selected' : ''}>${c.nome}</option>`)}</select></div>
                <div class="campo"><label for="au-acao">Fazer</label><select id="au-acao" name="acao"></select></div>
                <div class="campo" data-acao="TAREFA"><label for="au-titulo">Título da tarefa</label><input id="au-titulo" name="titulo" maxlength="160" value="${a?.acao === 'TAREFA' || !a ? a?.titulo || '' : ''}">
                    <div class="dica">Pode usar {cliente}, {oportunidade} e {lead}.</div></div>
                <div class="campo" data-acao="RESPONSAVEL"><label for="au-usuario">Novo responsável</label><select id="au-usuario" name="usuarioId">
                    ${usuarios.map(u => html`<option value="${u.id}" ${u.id === a?.usuarioId ? 'selected' : ''}>${u.nome}</option>`)}</select>
                    <div class="dica">Ex.: pré-venda qualificou → passa para o vendedor; venda ganha → passa para o pós-venda.</div></div>
                <div class="campo" data-acao="ETAPA"><label for="au-destino">Mover para</label><select id="au-destino" name="etapaDestinoId">
                    ${etapas.map(e => html`<option value="${e.id}" ${e.id === a?.etapaDestinoId ? 'selected' : ''}>${e.nome}</option>`)}</select></div>
                <div class="campo" data-acao="MENSAGEM"><label for="au-modelo">Modelo</label><select id="au-modelo" name="modeloId">
                    ${modelos.length ? modelos.map(m => html`<option value="${m.id}" ${m.id === a?.modeloId ? 'selected' : ''}>${m.canal === 'EMAIL' ? 'E-mail' : 'WhatsApp'} · ${m.nome}</option>`)
                        : html`<option value="">Nenhum modelo cadastrado</option>`}</select>
                    <div class="dica">Cria uma atividade para o responsável com o texto do modelo já preenchido (nome do contato, empresa...), pronta para enviar.</div></div>
                <div class="campo" data-prazo><label for="au-prazo">Prazo (dias depois)</label><input id="au-prazo" name="prazoDias" type="number" min="0" max="90" value="${a?.prazoDias ?? 1}">
                    <div class="dica">0 = para hoje.</div></div>
                <div class="botoes">
                    <button class="botao secundario" type="button" data-fechar>Cancelar</button>
                    <button class="botao" type="submit">Salvar</button>
                </div>
            </form>`);
        const form = el.querySelector('form');
        const tipoAtual = () => a?.tipo || form.tipo.value;
        const mostrar = (sel, sim) => { el.querySelector(sel).style.display = sim ? '' : 'none'; };
        const ajustarAcao = () => {
            const acao = form.acao.value;
            for (const k of Object.keys(ACOES)) mostrar(`[data-acao="${k}"]`, k === acao);
            mostrar('[data-prazo]', acao === 'TAREFA' || acao === 'MENSAGEM');
        };
        const ajustar = trocou => {
            const t = TIPOS[tipoAtual()];
            el.querySelector('[data-ajuda]').textContent = t.ajuda;
            mostrar('[data-so="dias"]', t.dias);
            mostrar('[data-so="etapa"]', t.etapa);
            mostrar('[data-so="campo"]', t.campo);
            const atual = trocou ? t.acoes[0] : (a?.acao || t.acoes[0]);
            montar(form.acao, html`${t.acoes.map(k => html`<option value="${k}" ${k === atual ? 'selected' : ''}>${ACOES[k]}</option>`)}`);
            if (trocou || !form.titulo.value) form.titulo.value = t.titulo;
            ajustarAcao();
        };
        form.tipo.addEventListener('change', () => ajustar(true));
        form.acao.addEventListener('change', ajustarAcao);
        ajustar(false);
        el.querySelector('[data-fechar]').addEventListener('click', () => resolve(false));
        aoEnviar(form, async d => {
            const corpo = { tipo: tipoAtual(), acao: d.acao, dias: Number(d.dias) || null, etapaId: Number(d.etapaId) || null,
                campo: d.campo || null, usuarioId: Number(d.usuarioId) || null, etapaDestinoId: Number(d.etapaDestinoId) || null,
                modeloId: Number(d.modeloId) || null, titulo: d.titulo, prazoDias: d.prazoDias === '' ? 0 : Number(d.prazoDias),
                ativo: a ? a.ativo : true };
            if (a) await api.put('/api/automacoes/' + a.id, corpo); else await api.post('/api/automacoes', corpo);
            fechar();
            aviso('Automação salva.');
            resolve(true);
        });
    });
}
