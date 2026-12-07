# Guia do porte das telas (JS puro → Vue 3)

Tudo o que as telas antigas importavam de `ui.js`, `comum.js`, `mensagem.js`, `anexos.js`, `mesclar.js`,
`notificacoes.js`, `perfil.js` e `telas/publico.js` tem um equivalente aqui. Portar uma tela é: copiar o HTML
do `html\`...\`` para o `<template>`, trocar os `${...}` por `{{ }}` / `v-if` / `v-for`, trocar os
`addEventListener` por `@click` / `@submit` e usar as peças abaixo. **Classes CSS, textos, caminhos e corpos
da API não mudam.**

Telas de referência (copie o estilo): `telas/Entrar.vue` e `telas/config/MotivosPerda.vue`.
Cada componente e utilitário tem no topo do arquivo um comentário com props, eventos e exemplo.

Importe com caminho relativo ou com o apelido `@` (= `web/src`): `import { reais } from '@/util/formato.js'`.

---

## 1. Esqueleto de uma tela

```vue
<!-- Uma linha dizendo o que a tela é (de telas/xxx.js). -->
<script setup>
import { inject, ref } from 'vue';
import { api } from '@/api.js';
import { useSessao } from '@/lojas/sessao.js';
import { aviso } from '@/util/aviso.js';
import { reais, data } from '@/util/formato.js';
import { formOportunidade, confirmar } from '@/util/formularios.js';
import Paginacao from '@/componentes/Paginacao.vue';

const props = defineProps({ params: { type: Array, default: () => [] } });   // "#/oportunidade/12" -> ['12']
const app = inject('app');          // ir(rota), sair(), entrou(sessao), recarregarEu(), redesenhar()
const sessao = useSessao();         // eu, usuario, empresa, papel, gerencia, admin, temModulo(k), moduloLigado(k)

const id = Number(props.params[0]);
const d = ref(await api.get('/api/oportunidades/' + id));    // await no topo: o App mostra "Carregando…"
async function recarregar() { d.value = await api.get('/api/oportunidades/' + id); }

async function editar() {
    if (await formOportunidade({ op: d.value.oportunidade, etapas: d.value.etapas })) recarregar();
}
</script>

<template>
    <a class="voltar" href="#/pipeline">← Pipeline</a>
    <div class="cartao">
        <h1>{{ d.oportunidade.titulo }}</h1>
        <button class="botao secundario" type="button" @click="editar">Editar</button>
    </div>
</template>
```

Regras:

- **`<script setup>`, JavaScript puro.** `defineProps({ params: Array })` em toda tela e sub-tela.
- **`const app = inject('app')` e `const sessao = useSessao()` logo no começo, antes do primeiro `await`.**
- **Erro lançado no topo do script** (ex.: a API recusou) vira a mensagem no lugar da tela — é o comportamento
  antigo; não precisa de `try/catch` para isso.
- **Recarregar** (`const recarregar = () => tela(el, ctx)` no antigo): guarde os dados em `ref` e busque de novo
  numa função `recarregar()`, como acima. `app.redesenhar()` remonta a tela inteira (passa pelo "Carregando…");
  use só quando a tela inteira depende de algo que mudou.
- **Nada de `innerHTML`, `querySelector` + `addEventListener` ou `v-html` com dado do servidor.** Texto do servidor
  entra por `{{ }}`. `v-html` só para conteúdo fixo do próprio código (como os traços do `Icone.vue`).
- **Links**: `<a href="#/contato/12">` continua funcionando (o roteador é por `#`); `<RouterLink to="/contato/12">`
  também. Para navegar por código: `app.ir('oportunidade/' + id)`.
- **Estado que sobrevive entre visitas** (no antigo, `let filtroResp = null` no topo do módulo): num SFC, o topo do
  `<script setup>` roda a cada montagem. Ponha esse estado num segundo bloco `<script>` comum no mesmo arquivo
  (`<script>const lembrado = { resp: null, pagina: 0 };</script>`) ou num `.js` ao lado.
- **Sub-tela** (aba de outra tela: as de Configurações, as do CRM, as do Relacionamento) fica numa pasta com o
  nome da tela-mãe: `telas/config/MotivosPerda.vue`, `telas/crm/Leads.vue`... A tela-mãe a desenha assim (a
  sub-tela pode usar `await` no topo, igual a uma tela):

  ```vue
  <script setup>
  import { defineAsyncComponent } from 'vue';
  const ABAS = { perda: defineAsyncComponent(() => import('./config/MotivosPerda.vue')) };
  </script>
  <template>
      <Suspense timeout="0">
          <component :is="ABAS[aba]" :key="aba" :params="params.slice(1)" />
          <template #fallback><div class="carregando">Carregando…</div></template>
      </Suspense>
  </template>
  ```

### O antigo `ctx`

| No código antigo | No novo |
|---|---|
| `ctx.params` | `props.params` |
| `ctx.eu`, `ctx.eu.usuario`, `ctx.eu.empresa` | `sessao.eu`, `sessao.usuario`, `sessao.empresa` |
| `ctx.eu.usuario.papel === 'ADMIN'` | `sessao.admin` (ou `sessao.papel`) |
| `ctx.eu.suporteVantia` | `sessao.eu.suporteVantia` |
| `ctx.ir('x/1')` | `app.ir('x/1')` |
| `ctx.entrou(s)`, `ctx.sair()`, `ctx.recarregarEu()` | `app.entrou(s)`, `app.sair()`, `app.recarregarEu()` |
| `tela(el, ctx)` de novo (recarregar) | `recarregar()` com `ref`, ou `app.redesenhar()` |
| 1º argumento `ctx` de `formOportunidade(ctx, ...)` etc. | **sumiu**: `formOportunidade({...})` |

---

## 2. De → para: `ui.js`

| Antigo | Novo | Como |
|---|---|---|
| `html\`...\``, `esc`, `seguro`, `montar` | o `<template>` | `{{ valor }}` já escapa; listas com `v-for`; condição com `v-if`. Não há equivalente a importar. |
| `aviso(msg, tipo)` | `aviso` de `@/util/aviso.js` | igual: `aviso('Salvo.')`, `aviso(e.message, 'erro')` |
| `lerForm(form)` | `v-model` | `const f = reactive({ nome: '' })` + `<input v-model="f.nome">`; o corpo da API é montado de `f` |
| `aoEnviar(form, acao)` | `<Formulario :acao="salvar">` (ou `useEnvio()` de `@/util/envio.js`) | ver seção 4 |
| `modal(html)` | `<Modal>` + `abrirModal` de `@/util/modais.js` | ver seção 3 |
| `el.querySelector('.modal').classList.add('largo')` | `<Modal largo>` | |
| `el.querySelector('#x').focus()` | diretiva `v-foco` de `@/util/foco.js` | `import { vFoco } from '@/util/foco.js'` e `<input v-foco>` |
| `dataHora`, `NOME_PAPEL`, `primeiroNome` | `@/util/formato.js` | mesmos nomes |
| `TEMAS`, `temaAtual`, `aplicarTema` | `@/util/tema.js` | mesmos nomes |

## 3. Modais

```js
import { abrirModal, confirmar, useModal } from '@/util/modais.js';

if (await confirmar('Excluir cliente', `Excluir "${o.nome}"?`, 'Excluir', true)) { ... }   // true | false
const r = await abrirModal(MeuForm, { cliente: o });                                       // resultado | null
```

**Como um formulário-modal resolve e fecha.** No antigo era `new Promise(resolve => { const { el, fechar } =
modal(...); ...; fechar(); resolve(salvo); })`. Agora o modal é um componente que desenha `<Modal>` e chama
`fechar(resultado)` — isso tira o modal da tela **e** entrega o resultado a quem chamou `abrirModal`:

```vue
<!-- telas/config/FormMeta.vue (ou no mesmo diretório da tela que usa) -->
<script setup>
import { reactive } from 'vue';
import { api } from '@/api.js';
import { aviso } from '@/util/aviso.js';
import { useModal } from '@/util/modais.js';
import Modal from '@/componentes/Modal.vue';
import Formulario from '@/componentes/Formulario.vue';

const props = defineProps({ meta: { type: Object, default: null } });
const { fechar } = useModal();                        // antes de qualquer await
const opcoes = await api.get('/api/metas/opcoes');    // pode usar await: o modal só aparece quando chegar
const f = reactive({ valor: props.meta?.valor ?? '' });

async function salvar() {
    const salvo = await api.put('/api/metas/' + props.meta.id, { valor: f.valor });
    aviso('Meta salva.');
    fechar(salvo);                                    // fecha e devolve `salvo`
}
</script>

<template>
    <Modal>
        <h2>Meta</h2>
        <Formulario :acao="salvar" v-slot="{ enviando }">
            <div class="campo"><label for="m-valor">Valor</label><input id="m-valor" v-model="f.valor"></div>
            <div class="botoes">
                <button class="botao secundario" type="button" @click="fechar()">Cancelar</button>
                <button class="botao" type="submit" :disabled="enviando">Salvar</button>
            </div>
        </Formulario>
    </Modal>
</template>
```

- `fechar()` sem argumento, Esc e clique fora devolvem `null`. Se o antigo devolvia outra coisa ao cancelar
  (`resolve(false)`), use `<Modal :cancelado="false">` e `@click="fechar(false)"`. `cancelado` também aceita função
  (`:cancelado="() => gravou"`, como no `FormImportar.vue`).
- Os antigos `data-fechar` viram `@click="fechar()"`.
- O componente aberto enxerga Pinia, o roteador e `inject('app')`, igual a uma tela.
- Se o componente lançar erro ao abrir (ex.: a API recusou no `await` do topo), sai um aviso de erro e
  `abrirModal` devolve `null`.
- Um modal que abre outro por cima (ex.: confirmar dentro de um formulário): só chamar `confirmar(...)` /
  `abrirModal(...)`. Para **trocar** um modal por outro e só responder no fim, veja `FormLead.vue`
  (`<Modal v-if="!escondido">`).
- Modal simples dentro do template de uma tela, sem promessa: `<Modal v-if="aberto" @fechar="aberto = false">`.

## 4. Formulários (o antigo `aoEnviar`)

```vue
<Formulario :acao="salvar" v-slot="{ enviando }">        <!-- vira <form novalidate> + <div class="erro-form"> -->
    ...campos com v-model...
    <button class="botao" type="submit" :disabled="enviando">Salvar</button>
</Formulario>
```

`salvar` é uma função (pode ser `async`); se lançar erro, a mensagem aparece na `.erro-form` e nada mais acontece.
Validação é `throw new Error('Escolha o motivo da perda.')`, como antes. `class`/`style` passados ao `<Formulario>`
vão para o `<form>`. Quando a `.erro-form` não é o primeiro filho do `<form>` (ex.: vem depois de um `<h1>`, como em
`crm-criar-oportunidade.js`), use o composable e escreva o `<form>` na mão:

```vue
<script setup>
import { useEnvio } from '@/util/envio.js';
const { enviando, erro, enviar } = useEnvio();
</script>
<template>
    <form class="cartao form-pagina" novalidate @submit.prevent="enviar(salvar)">
        <h1>Criar oportunidade</h1>
        <div class="erro-form" role="alert">{{ erro }}</div>
        ...
    </form>
</template>
```

Formulário sem `.erro-form` (o erro saía como aviso): `<Formulario sem-caixa>` ou `useEnvio({ semCaixa: true })`.
Dois botões de enviar com destinos diferentes (`data-depois`): `@click="depois = 'outra'"` em cada botão, com `depois`
num `ref`/`let`, e leia dentro de `salvar`.

## 5. De → para: `comum.js`

### Formatos e constantes — `@/util/formato.js` (mesmos nomes, mesmo resultado)

`reais`, `reaisCurto`, `data`, `dataHora`, `quando`, `diasDesde`, `paraInputData`, `paraInputDataHora`, `lerValor`,
`valorParaInput`, `digitos`, `ehCelular`, `linkWhats`, `cnpjFmt`, `iniciais`, `primeiroNome`, `NOME_PAPEL`,
`TIPO_ATIVIDADE`, `RESULTADO_LIGACAO`, `STATUS_OP`, `STATUS_LEAD`, `SITUACAO`, `MOTIVOS_PERDA`, `LAYOUT_INTEGRACAO`.
Novos, de apoio: `numOuNull` (o `numOuNull` que cada tela repetia), `hojeIso()`, `valorCampo(def, valor)`.

No template use direto: `{{ reais(o.valor) }}`, `{{ data(o.previsaoFechamento) }}`.

### Buscas em cache — `@/util/dados.js`

| Antigo | Novo |
|---|---|
| `camposDe(ent)`, `esquecerCampos()` | iguais |
| `opcoesCrm()` | igual |
| `equipe()`, `esquecerEquipe()` | iguais |
| `modelos()`, `esquecerModelos()` (de `mensagem.js`) | iguais (também reexportados por `@/util/mensagem.js`) |

O cache agora é esquecido sozinho quando o login muda (antes vazava de uma conta para a outra na mesma aba).

### Sessão e personalização (também o antigo `perfil.js`)

| Antigo | Novo |
|---|---|
| `gerencia(ctx)` | `sessao.gerencia` (`useSessao()`) |
| `temModulo(k)`, `moduloLigado(k)` | `sessao.temModulo(k)`, `sessao.moduloLigado(k)` |
| `campoOp(k)`, `tiposOp()` | `sessao.campoOp(k)`, `sessao.tiposOp()` — ou as funções de `@/util/campos-op.js` (mesmos nomes) |
| `definirPerfil(...)` | não existe: a loja `sessao` já guarda a personalização e os módulos |

### Peças que devolviam HTML → componentes (`@/componentes/`)

| Antigo | Novo | Exemplo |
|---|---|---|
| `seloSituacao(s)` | `Selo.vue` | `<Selo tipo="situacao" :valor="o.situacao" />` |
| `seloFarol(f)` | `Selo.vue` | `<Selo tipo="farol" :valor="o.farol" />` |
| `seloLead(s)` | `Selo.vue` | `<Selo tipo="lead" :valor="l.status" />` |
| `seloStatus(s)` | `Selo.vue` | `<Selo tipo="status" :valor="o.status" />` |
| `notaLead(n)` | `Selo.vue` | `<Selo tipo="nota" :valor="l.pontuacao" />` |
| `htmlCampos(defs, valores)` + `lerCampos(form, defs)` | `CamposPersonalizados.vue` | `const extras = ref();` `<CamposPersonalizados v-model="extras" :defs="defs" :valores="op?.extras" />` → no corpo: `extras: extras.value` |
| `mostrarCampos(defs, valores)` | `MostrarCampos.vue` | dentro do `<dl class="dados">`: `<MostrarCampos :defs="defs" :valores="o.extras" />` |
| `botoesContato(c)` | `BotoesContato.vue` | `<div class="acoes-contato"><BotoesContato :contato="c" @acao="(tipo, destino, ev) => ..." /></div>` |
| `campoBusca({...})` + `ligarBuscas(el)` | `CampoBusca.vue` | `const empresa = ref(null);` `<CampoBusca v-model="empresa" nome="organizacaoId" tipo="organizacoes" rotulo="Empresa" dica="..." />` → `empresa.value?.id ?? null` |
| `campoResponsavel(ctx, atualId, rotulo, rodizio)` | `CampoResponsavel.vue` | `const responsavelId = ref(op?.responsavel?.id ?? null);` `<CampoResponsavel v-model="responsavelId" />` |
| `filtroResponsavel(ctx, atual, aoMudar)` | `FiltroResponsavel.vue` | `<FiltroResponsavel v-model="resp" @update:model-value="recarregar" />` |
| `gradeDe(itens)` | `GradeDe.vue` | `<GradeDe :n="quantos">...campos...</GradeDe>` |
| `camposProdutoTipo(pre, {...})` | `CamposProdutoTipo.vue` | `<CamposProdutoTipo pre="f" :form="f" :produtos="produtos" />` (slots `#antes` / `#depois` para outro campo na mesma grade; `sem-produto`) |
| `camposValores(pre, op)` | `CamposValores.vue` | `<CamposValores pre="f" :form="f" />` |
| `lerFixos(d, op)` | `lerFixos(f, op)` de `@/util/campos-op.js` | `const f = reactive({ titulo: '', ...fixosIniciais(op) })` → `...lerFixos(f, op)` |
| `barras(itens, { vazio })` | `Barras.vue` | `<Barras :itens="itens" vazio="Sem dados no período." />` |
| `paginacao(p)` + `[data-pagina]` | `Paginacao.vue` | `<Paginacao :p="r" @pagina="n => { f.pagina = n; recarregar(); }" />` |
| `listaAtividades(lista, { vazio })` + `ligarAtividades(...)` | `ListaAtividades.vue` | `<ListaAtividades :atividades="pendentes" vazio="Nenhuma pendência." @mudou="recarregar" />` |
| `itemAtividade(a, { mostrarVinculo })` + `ligarAtividades(...)` | `ItemAtividade.vue` | `<ul class="atividades"><ItemAtividade v-for="a in lista" :key="a.id" :a="a" mostrar-vinculo @mudou="recarregar" /></ul>` |

`ligarBuscas` e `ligarAtividades` não existem mais: os componentes já vêm "ligados".

A ficha do cliente interceptava o clique dos botões de contato (`data-acao-contato`); agora é o evento `@acao`:

```js
async function aoContatar(c, tipo, destino, ev) {          // tipo: 'Telefone' | 'WhatsApp' | 'E-mail'
    if (tipo === 'WhatsApp' || tipo === 'E-mail') {
        ev.preventDefault();
        if (await enviarMensagem({ canal: tipo === 'WhatsApp' ? 'WHATSAPP' : 'EMAIL', destino, contato: { id: c.id, nome: c.nome }, org: ref })) recarregar();
        return;
    }
    setTimeout(() => registrar({ tipoInicial: tipo, contatoId: c.id }), 300);
}
```

### Formulários-modal — `@/util/formularios.js` (mesmos nomes; some o `ctx`)

| Antigo | Novo | Devolve |
|---|---|---|
| `confirmar(titulo, texto, botao, perigo)` | igual (também em `@/util/modais.js`) | `true` / `false` |
| `formOportunidade(ctx, { op, etapas, inicial })` | `formOportunidade({ op, etapas, inicial })` | oportunidade salva / `null` |
| `formOrganizacao(ctx, org)` | `formOrganizacao(org)` | cliente salvo / `null` |
| `formContato(ctx, contato, inicial)` | `formContato(contato, inicial)` | contato salvo / `null` |
| `formAtividade(ctx, { atividade, vinculo, tipoInicial, prazoInicial })` | `formAtividade({ ... })` | atividade salva / `null` |
| `formLead(ctx, lead)` | `formLead(lead)` | lead salvo / `{ convertido: op }` / `{ excluido: true }` / `null` |
| `formConverter(lead)` | igual | oportunidade / `null` |
| `formImportar(qual)` | igual | `true` se algo foi gravado |
| `mostrarLayout(qual)` | igual | — |
| `formPerder(op)` | igual | oportunidade / `null` |
| `formPosVenda(org)` | igual | cliente salvo / `null` |
| `formRelacionamento(org, contatos, { registro, tipoInicial, contatoId })` | igual | `true` / `false` |

Cada um é um componente (`FormOportunidade.vue`, `FormOrganizacao.vue`, `FormContato.vue`, `FormAtividade.vue`,
`FormLead.vue`, `FormConverter.vue`, `FormImportar.vue`, `MostrarLayout.vue`, `FormPerder.vue`, `FormPosVenda.vue`,
`FormRelacionamento.vue`, `Confirmar.vue`) aberto com `abrirModal`. Use as funções; os componentes servem de modelo
para os modais próprios de cada tela (`formMatriz` da ficha do cliente, `editarItens` da oportunidade etc.), que
devem virar um componente ao lado da tela, aberto com `abrirModal`.

## 6. De → para: `mensagem.js`, `anexos.js`, `mesclar.js`, `notificacoes.js`, `publico.js`

| Antigo | Novo | Exemplo |
|---|---|---|
| `modelos()`, `esquecerModelos()` | `@/util/dados.js` (ou `@/util/mensagem.js`) | iguais |
| `VARIAVEIS`, `preencher(texto, v)` | `@/util/mensagem.js` | iguais |
| `enviarMensagem(ctx, { canal, destino, contato, org })` | `enviarMensagem({ canal, destino, contato, org })` de `@/util/formularios.js` (`FormMensagem.vue`) | `true` / `false` |
| `blocoAnexos(caixa, ctx, alvo)` | `BlocoAnexos.vue` | `<section class="cartao"><BlocoAnexos :alvo="{ oportunidadeId: id }" /></section>` |
| `mesclar(principal)` | `mesclar(principal)` de `@/util/formularios.js` (`FormMesclar.vue`) | `true` / `false` |
| `iniciarSino(botao, painel)` | `Sino.vue` | já está na `Casca.vue`; as telas não usam |
| `moldura(formulario)` | `MolduraPublica.vue` | `<MolduraPublica><h1>Entrar</h1>...</MolduraPublica>` |

Outros módulos que já existiam no front novo: `api.js` (igual ao antigo), `tempo-real.js` (`aoEvento`), `util/aviso.js`,
`util/instalar.js` (`podeInstalar`, `instalar`, `quandoMudar`, `jaInstalado`), `util/celular.js`, `componentes/Icone.vue`.

## 7. Celular (`util/celular.js`)

Continua valendo por atributo/classe, sem a tela fazer nada: `.cartao.filtros` ou `data-cel="filtros"` (com
`data-cel-titulo` opcional) vira bloco recolhido; `<table data-cel="cartoes">` vira cartões; o `<h1>` igual ao título
da barra some no celular. `window.VantiaCelular.melhorar(fn)` e `.ehCelular()` continuam. A gaveta do menu agora é da
`Casca.vue` (`VantiaCelular.fecharMenu()` só pede o fechamento).

## 8. Armadilhas encontradas

1. **Chame `inject`, `useSessao`, `useRoute`, `useModal`, `onMounted`... antes do primeiro `await`** do
   `<script setup>`. Depois de um `await` dentro de uma função comum (fora do topo) eles não funcionam.
2. **Não dê a uma variável do script o mesmo nome de uma prop** com outro valor (`const etapas = props.etapas || await ...`):
   o template pode pegar a prop. Use outro nome (`listaEtapas`).
3. **Variável usada no template tem de ser `ref`/`reactive`** (ou constante). Um `let` comum muda sem a tela perceber.
4. **`<select :value="x">` com opções que chegam depois não se marca sozinho.** Use `v-model` ou `:selected` em cada
   `<option>` (veja `FiltroResponsavel.vue`). Dê sempre `:value` explícito às opções de `v-for`.
5. **`v-model` em `<input type="number">` entrega número** (ou `''`). `numOuNull` cobre os dois casos.
   Campos de dinheiro continuam texto: leia com `lerValor` (que lança erro — deixe o `<Formulario>` mostrar).
6. **Componentes sem elemento em volta** (`BotoesContato`, `BlocoAnexos`, `MostrarCampos`, `GradeDe`, `Selo` de farol,
   `ListaAtividades`): `class`/`style` passados a eles não têm onde cair. Ponha o elemento em volta, como o antigo fazia.
7. **Selecionou num `CampoBusca` por fora** (ex.: depois de "Cadastrar cliente"): basta trocar o `v-model`
   (`empresa.value = { id: org.id, nome: org.nome }`); não mexa nos inputs.
8. **Abrir aba/arquivo dentro de um envio** (`window.open` do WhatsApp): faça antes do primeiro `await` da ação — o
   `<Formulario>` chama a ação dentro do próprio clique, como o antigo.
9. **Esc com modais empilhados fecha só o de cima** (o antigo fechava todos de uma vez). **`confirmar` fechado por Esc
   agora devolve `false`** (no antigo a promessa ficava sem resposta).
10. **Os corpos enviados não levam mais os campos `x_<id>`** que o `lerForm` antigo mandava junto por acidente; os
    campos personalizados vão só em `extras`, como o servidor espera.
11. **Bloco de filtros (`.cartao.filtros` / `data-cel="filtros"`): não use `:class` dinâmico no próprio elemento do
    bloco.** O `celular.js` põe ali as classes `cel-filtros`/`cel-aberto` e o Vue as apagaria ao reescrever a classe.
    `class` fixa pode. Dentro do bloco, o botão "Filtros" é do `celular.js`: não conte com `:first-child`.
12. **`<datalist id="origens">`** existe em mais de um formulário com o mesmo id (já era assim). Em tela nova, use um
    id com o prefixo da tela.
13. **`abrirModal` acha o app pelo elemento `[data-v-app]`** (o `#raiz`) e lê de lá o `provide('app')` do `App.vue`.
    Se um dia o `App.vue` deixar de ser o componente raiz, ou o `provide('app')` mudar de lugar, ajuste `contexto()`
    em `util/modais.js`.
14. **`aoEvento(...)` devolve a função que para de ouvir**: guarde e chame em `onUnmounted` (veja `Sino.vue`).
    Listeners em `document`/`window` (Esc, clique fora) também: `onMounted` para pôr, `onUnmounted` para tirar.
