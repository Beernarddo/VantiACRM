import { api } from '../api.js';
import { html, montar, aoEnviar, aviso } from '../ui.js';

const formatarCnpj = d => {
    const s = String(d || '').replace(/\D/g, '');
    return s.length === 14 ? s.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : s;
};

export async function tela(el, ctx) {
    const e = await api.get('/api/empresa');
    montar(el, html`
        <div class="cabecalho"><div><h1>Empresa</h1><p class="suave">Dados da conta da sua empresa no Vantia CRM.</p></div></div>
        <div class="cartao" style="max-width:560px">
            <form novalidate>
                <div class="erro-form" role="alert"></div>
                <div class="campo"><label for="nome">Nome da empresa</label><input id="nome" name="nome" maxlength="160" value="${e.nome}" required></div>
                <div class="campo"><label for="documento">CNPJ</label><input id="documento" name="documento" inputmode="numeric" maxlength="20" value="${formatarCnpj(e.documento)}" placeholder="00.000.000/0000-00"></div>
                <button class="botao" type="submit">Salvar</button>
            </form>
        </div>`);
    aoEnviar(el.querySelector('form'), async d => {
        await api.put('/api/empresa', d);
        aviso('Dados da empresa salvos.');
        await ctx.recarregarEu();
    });
}
