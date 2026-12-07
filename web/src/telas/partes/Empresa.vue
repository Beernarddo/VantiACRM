<!-- Configurações > Conta e funil (#/configuracoes/conta, admin): dados da empresa, limites de desconto
     e as etapas do funil. (de telas/empresa.js) -->
<script setup>
import { inject, nextTick, reactive, ref } from 'vue';
import { api } from '../../api.js';
import { aviso } from '../../util/aviso.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');

const formatarCnpj = d => {
    const s = String(d || '').replace(/\D/g, '');
    return s.length === 14 ? s.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, '$1.$2.$3/$4-$5') : s;
};
const pct = v => (v == null ? '' : String(v).replace('.', ','));

const [e, etapas, desc] = await Promise.all([api.get('/api/empresa'), api.get('/api/funil/etapas'), api.get('/api/empresa/descontos')]);

// ---------- dados da empresa ----------
const empresa = reactive({ nome: e.nome, documento: formatarCnpj(e.documento) });
async function salvarEmpresa() {
    await api.put('/api/empresa', { nome: empresa.nome, documento: empresa.documento });
    aviso('Dados da empresa salvos.');
    await app.recarregarEu();
}

// ---------- limites de desconto ----------
const descontos = reactive({ vendedor: pct(desc.vendedor), gestor: pct(desc.gestor) });
async function salvarDescontos() {
    const num = v => {
        const s = String(v || '').trim().replace('%', '').replace(',', '.');
        if (!s) return null;
        const n = Number(s);
        if (!Number.isFinite(n)) throw new Error('Use só números (ex.: 10 ou 12,5).');
        return n;
    };
    await api.put('/api/empresa/descontos', { vendedor: num(descontos.vendedor), gestor: num(descontos.gestor) });
    aviso('Limites de desconto salvos.');
}

// ---------- editor de etapas: estado local, salvo de uma vez ----------
// Cada linha ganha uma `chave` só da tela (etapa nova ainda não tem id) para o v-for acompanhar a ordem.
let proxima = 0;
const comChave = x => ({ chave: ++proxima, id: x.id, nome: x.nome, probabilidade: x.probabilidade });
const lista = ref(etapas.map(comChave));
const caixa = ref(null);

function trocar(i, j) {
    [lista.value[i], lista.value[j]] = [lista.value[j], lista.value[i]];
}
async function adicionar() {
    lista.value.push(comChave({ id: null, nome: '', probabilidade: 50 }));
    await nextTick();
    caixa.value?.querySelector('.etapa-linha:last-child [data-nome]')?.focus();
}
async function salvarEtapas() {
    const salvo = await api.put('/api/funil/etapas',
        lista.value.map(x => ({ id: x.id, nome: x.nome, probabilidade: Number(x.probabilidade || 0) })));
    lista.value = salvo.map(comChave);
    aviso('Etapas salvas.');
}
</script>

<template>
    <div class="grade-2" style="align-items:start">
        <div>
            <div class="cartao">
                <h2>Dados da sua empresa</h2>
                <Formulario :acao="salvarEmpresa" v-slot="{ enviando }" data-empresa>
                    <div class="campo"><label for="nome">Nome da empresa</label><input id="nome" v-model="empresa.nome" name="nome" maxlength="160" required></div>
                    <div class="campo"><label for="documento">CNPJ</label><input id="documento" v-model="empresa.documento" name="documento" inputmode="numeric" maxlength="20" placeholder="00.000.000/0000-00"></div>
                    <button class="botao" type="submit" :disabled="enviando">Salvar</button>
                </Formulario>
            </div>
            <div class="cartao">
                <h2>Limites de desconto</h2>
                <p class="suave pequeno">Desconto máximo por item na proposta sem pedir aprovação. Acima disso, a proposta fica
                    "aguardando aprovação" e o PDF só sai depois que o gestor (até o limite dele) ou o administrador aprovar. Vazio = sem limite.</p>
                <Formulario :acao="salvarDescontos" v-slot="{ enviando }" data-descontos>
                    <div class="grade-2 compacta">
                        <div class="campo"><label for="d-vend">Vendedor (%)</label><input id="d-vend" v-model="descontos.vendedor" name="vendedor" inputmode="decimal" placeholder="sem limite"></div>
                        <div class="campo"><label for="d-gest">Gestor (%)</label><input id="d-gest" v-model="descontos.gestor" name="gestor" inputmode="decimal" placeholder="sem limite"></div>
                    </div>
                    <button class="botao" type="submit" :disabled="enviando">Salvar limites</button>
                </Formulario>
            </div>
        </div>
        <div class="cartao">
            <h2>Etapas do funil</h2>
            <p class="suave pequeno">Na ordem em que a venda acontece. A chance (%) é usada na previsão ponderada do painel. "Ganha" e "Perdida" não são etapas: são o resultado.</p>
            <Formulario :acao="salvarEtapas" v-slot="{ enviando }" data-etapas>
                <div ref="caixa" class="etapas-config" data-lista>
                    <div v-for="(x, i) in lista" :key="x.chave" class="etapa-linha">
                        <div class="ordem">
                            <button class="botao secundario mini" type="button" :disabled="i === 0" :aria-label="'Subir ' + x.nome" @click="trocar(i, i - 1)">▲</button>
                            <button class="botao secundario mini" type="button" :disabled="i === lista.length - 1" :aria-label="'Descer ' + x.nome" @click="trocar(i, i + 1)">▼</button>
                        </div>
                        <input v-model="x.nome" data-nome maxlength="60" :aria-label="'Nome da etapa ' + (i + 1)">
                        <div class="prob"><input v-model="x.probabilidade" data-prob type="number" min="0" max="100" :aria-label="'Chance da etapa ' + (i + 1) + ' em %'"><span class="suave">%</span></div>
                        <button class="botao secundario mini" type="button" :aria-label="'Remover ' + x.nome" :disabled="lista.length === 1" @click="lista.splice(i, 1)">Remover</button>
                    </div>
                </div>
                <div style="display:flex;gap:8px;flex-wrap:wrap">
                    <button class="botao secundario" type="button" @click="adicionar">+ Etapa</button>
                    <button class="botao" type="submit" :disabled="enviando">Salvar etapas</button>
                </div>
            </Formulario>
        </div>
    </div>
</template>
