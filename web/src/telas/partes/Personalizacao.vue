<!-- Configurações > Personalização (#/configuracoes/personalizacao, suporte Vantia): o CRM se ajusta ao tipo de
     negócio do cliente. Modelo de partida (segmento) + ajuste fino: módulos do menu, campos da oportunidade e
     opções do Tipo. (de telas/personalizacao.js) -->
<script setup>
import { inject, reactive, ref } from 'vue';
import { api } from '../../api.js';
import { useSessao } from '../../lojas/sessao.js';
import { aviso } from '../../util/aviso.js';
import { confirmar } from '../../util/modais.js';
import { useEnvio } from '../../util/envio.js';
import Formulario from '../../componentes/Formulario.vue';

defineProps({ params: { type: Array, default: () => [] } });
const app = inject('app');
const sessao = useSessao();

const atual = sessao.empresa.segmento || 'ASSINATURA';
const [p, op] = await Promise.all([api.get('/api/empresa/personalizacao'), api.get('/api/empresa/personalizacao/opcoes')]);

// ---------- modelo do negócio ----------
const segmento = ref(op.segmentos.some(s => s.codigo === atual) ? atual : null);
const trocarFunil = ref(false);

async function aplicarModelo() {
    const s = op.segmentos.find(x => x.codigo === segmento.value);
    if (!s) throw new Error('Escolha um modelo.');
    const trocar = trocarFunil.value;
    const ok = await confirmar('Aplicar o modelo "' + s.nome + '"?',
        'Menu, campos e opções do Tipo voltam ao padrão desse modelo (os ajustes de hoje são substituídos).'
        + (trocar ? ' As etapas do funil viram: ' + s.etapas.join(', ') + '.' : ''), 'Aplicar');
    if (!ok) return;
    await api.post('/api/empresa/segmento', { segmento: s.codigo, trocarFunil: trocar });
    aviso('Modelo aplicado.');
    await app.recarregarEu();
}

// ---------- ajuste fino ----------
const { enviando: salvandoAjuste, erro: erroAjuste, enviar: enviarAjuste } = useEnvio();
const ajuste = reactive({
    /** Módulos ligados (marcados); o servidor guarda os desligados. */
    ligados: Object.keys(op.modulos).filter(k => !p.modulosDesligados.includes(k)),
    campos: Object.fromEntries(Object.keys(op.campos).map(k => [k, { visivel: !!p.campos[k].visivel, rotulo: p.campos[k].rotulo }])),
    tipos: p.tipos.join('\n'),
});

async function salvarAjuste() {
    const campos = {};
    Object.keys(op.campos).forEach(k => { campos[k] = { visivel: ajuste.campos[k].visivel, rotulo: ajuste.campos[k].rotulo }; });
    await api.put('/api/empresa/personalizacao', {
        modulosDesligados: Object.keys(op.modulos).filter(k => !ajuste.ligados.includes(k)),
        campos,
        tipos: String(ajuste.tipos || '').split('\n').map(t => t.trim()).filter(Boolean),
    });
    aviso('Personalização salva.');
    await app.recarregarEu();
}
</script>

<template>
    <div class="cartao" style="max-width:920px">
        <h2>Modelo do seu negócio</h2>
        <p class="suave pequeno">Ponto de partida pronto para o tipo de venda: menu, campos da oportunidade e opções do "Tipo".
            Depois de aplicar, ajuste o que quiser logo abaixo.</p>
        <Formulario :acao="aplicarModelo" v-slot="{ enviando }" data-modelo>
            <div class="modelos">
                <label v-for="s in op.segmentos" :key="s.codigo" class="modelo">
                    <input v-model="segmento" type="radio" name="segmento" :value="s.codigo">
                    <span>
                        <strong>{{ s.nome }} <span v-if="s.codigo === atual" class="selo verde">atual</span></strong>
                        <span class="suave pequeno">{{ s.descricao }}</span>
                        <span class="pequeno">Funil: {{ s.etapas.join(' › ') }}</span>
                    </span>
                </label>
            </div>
            <label class="linha-check"><input v-model="trocarFunil" type="checkbox" name="trocarFunil">
                Trocar também as etapas do funil e os motivos de perda (só enquanto a conta não tem oportunidades)</label>
            <button class="botao" type="submit" :disabled="enviando">Aplicar modelo</button>
        </Formulario>
    </div>

    <form data-ajuste class="cartao" style="max-width:920px" novalidate @submit.prevent="enviarAjuste(salvarAjuste)">
        <h2>Ajuste fino</h2>
        <div class="erro-form" role="alert">{{ erroAjuste }}</div>
        <h3 class="secao-form">Menu</h3>
        <p class="suave pequeno">Desligue o que a empresa não usa. Os dados não são apagados: ligando de novo, tudo volta.</p>
        <div class="caixas">
            <label v-for="(nome, k) in op.modulos" :key="k" class="tipo"><input v-model="ajuste.ligados" type="checkbox" :value="k"><span>{{ nome }}</span></label>
        </div>

        <h3 class="secao-form">Campos da oportunidade</h3>
        <p class="suave pequeno">Esconda o que não faz sentido e troque o nome do que fica (ex.: "Instalação" vira "Frete").
            O valor sempre aparece, porque é ele que soma no funil, nas metas e na previsão.</p>
        <div class="campos-perso">
            <div v-for="(original, k) in op.campos" :key="k" class="linha-perso">
                <label class="linha-check"><input v-model="ajuste.campos[k].visivel" type="checkbox" :disabled="k === 'valor'"> {{ original }}</label>
                <input v-model="ajuste.campos[k].rotulo" maxlength="40" :aria-label="'Nome do campo ' + original" :placeholder="original">
            </div>
        </div>

        <div class="campo"><label for="pz-tipos">Opções do campo "{{ p.campos.tipo.rotulo }}"</label>
            <textarea id="pz-tipos" v-model="ajuste.tipos" name="tipos" rows="5"></textarea>
            <div class="dica">Uma por linha (até 20).</div></div>
        <button class="botao" type="submit" :disabled="salvandoAjuste">Salvar ajustes</button>
    </form>
</template>
