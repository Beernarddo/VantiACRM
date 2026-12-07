// Vantia no celular: o comportamento que o CSS sozinho não resolve (par do estilos/celular.css).
// Script comum, sem import, usado pelo CRM e pelo Console (entra com `import './util/celular.js'` na entrada).
// Não conhece nenhuma tela: trabalha por seletor/atributo, então uma tela nova ganha tudo isto só de usar
// as mesmas classes ou os data-cel.
//
// Convivência com o Vue:
//   - A gaveta do menu é da casca (Casca.vue): ela guarda o estado, põe a classe `menu-aberto`, o
//     `aria-expanded` do botão e fecha com Esc e ao trocar de tela. Aqui não se mexe mais nisso;
//     VantiaCelular.fecharMenu() só PEDE o fechamento (evento `vantia:fechar-menu`, que a casca escuta).
//   - O Vue atualiza a tela aos pedaços (não redesenha tudo), então cada encaixe abaixo pode rodar várias
//     vezes sobre o mesmo elemento: todos conferem o que já fizeram antes de fazer de novo.
//   - O que este script põe na tela (botão "Filtros", classes cel-*, data-rotulo) fica fora do controle do
//     Vue. Por isso, num bloco de filtros, NÃO use `:class` dinâmico no próprio elemento do bloco (o Vue
//     reescreveria a classe e o bloco "abriria" sozinho; se acontecer, o próximo desenho corrige).
//
// Para acrescentar algo no futuro:
//   - ajuste que vale para toda tela  -> uma função nova chamada em preparar()
//   - ajuste de uma tela só           -> VantiaCelular.melhorar(fn) dentro da própria tela
(function () {
    'use strict';
    var doc = document.documentElement;
    var raiz = document.getElementById('raiz');
    var TELA_PEQUENA = matchMedia('(max-width: 860px)');
    var TOQUE = matchMedia('(pointer: coarse)');
    var melhorias = [];
    var filtrosAbertos = {}; // "rota:posição" -> true, para o bloco não fechar a cada redesenho da tela

    function ehCelular() { return TELA_PEQUENA.matches; }
    function rota() { return location.hash.replace(/^#\/?/, '').split(/[/?]/)[0]; }

    // ── 1. TECLADO ─────────────────────────────────────────────────────────
    // O teclado do iPhone cobre a tela sem encolher a janela. A altura que sobrou vai para --vv-altura
    // (usada pela folha do modal e pela conversa em tela cheia) e <html> ganha .teclado-aberto.
    var vv = window.visualViewport;
    function medirTeclado() {
        doc.style.setProperty('--vv-altura', Math.round(vv.height) + 'px');
        doc.style.setProperty('--vv-topo', Math.round(vv.offsetTop) + 'px');
        // Só em tela de toque e sem zoom de pinça, senão um zoom no notebook passaria por teclado.
        doc.classList.toggle('teclado-aberto', TOQUE.matches && vv.scale <= 1.01 && window.innerHeight - vv.height > 120);
    }
    if (vv) {
        vv.addEventListener('resize', medirTeclado);
        vv.addEventListener('scroll', medirTeclado);
        medirTeclado();
    }

    // ── 2. GAVETA DO MENU ──────────────────────────────────────────────────
    // Quem abre, fecha e conta ao leitor de tela é a casca (estado reativo). Daqui só sai o pedido.
    function fecharMenu() { window.dispatchEvent(new Event('vantia:fechar-menu')); }

    // ── 3. FILTROS RECOLHIDOS ──────────────────────────────────────────────
    // .cartao.filtros e qualquer [data-cel~="filtros"] ganham um botão "Filtros" como primeiro filho.
    // O botão existe sempre; fora do celular o CSS esconde e o bloco aparece inteiro.
    function prepararFiltros() {
        var blocos = document.querySelectorAll('.cartao.filtros, [data-cel~="filtros"]');
        for (var i = 0; i < blocos.length; i++) {
            var bloco = blocos[i];
            var chave = rota() + ':' + i;
            var botao = null;
            for (var f = bloco.firstElementChild; f; f = f.nextElementSibling) {
                if (f.classList.contains('cel-filtro-botao')) { botao = f; break; }
            }
            if (!botao) {
                botao = document.createElement('button');
                botao.type = 'button';
                botao.className = 'cel-filtro-botao';
                botao.addEventListener('click', alternarFiltros);
            }
            // O Vue pode ter posto filhos antes do botão ou reescrito a classe do bloco: repõe o que faltar.
            if (bloco.firstChild !== botao) bloco.insertBefore(botao, bloco.firstChild);
            var titulo = bloco.getAttribute('data-cel-titulo') || 'Filtros';
            if (botao.textContent !== titulo) botao.textContent = titulo;
            botao.setAttribute('data-cel-chave', chave);
            var aberto = !!filtrosAbertos[chave];
            if (!bloco.classList.contains('cel-filtros')) bloco.classList.add('cel-filtros');
            if (bloco.classList.contains('cel-aberto') !== aberto) bloco.classList.toggle('cel-aberto', aberto);
            if (botao.getAttribute('aria-expanded') !== String(aberto)) botao.setAttribute('aria-expanded', String(aberto));
        }
    }
    function alternarFiltros() {
        var botao = this, bloco = botao.parentElement;
        if (!bloco) return;
        var aberto = bloco.classList.toggle('cel-aberto');
        filtrosAbertos[botao.getAttribute('data-cel-chave')] = aberto;
        botao.setAttribute('aria-expanded', String(aberto));
    }

    // ── 4. TABELA EM CARTÕES ───────────────────────────────────────────────
    // <table data-cel="cartoes">: cada célula recebe em data-rotulo o título da sua coluna, que o CSS
    // mostra ao lado do valor quando a linha vira cartão. Se a tela já pôs o data-rotulo dela, vale o dela.
    function prepararTabelas() {
        var tabelas = document.querySelectorAll('table[data-cel~="cartoes"]');
        for (var t = 0; t < tabelas.length; t++) {
            var titulos = [].map.call(tabelas[t].querySelectorAll('thead th'), function (th) { return th.textContent.replace(/[▲▼]/g, '').trim(); });
            var linhas = tabelas[t].querySelectorAll('tbody tr');
            for (var l = 0; l < linhas.length; l++) {
                var celulas = linhas[l].children;
                for (var c = 0; c < celulas.length; c++) {
                    var cel = celulas[c];
                    // data-rotulo posto pela própria tela (sem a marca data-cel-auto) fica como está.
                    if (cel.hasAttribute('data-rotulo') && !cel.hasAttribute('data-cel-auto')) continue;
                    // O Vue reaproveita as células quando as colunas mudam: confere sempre, não só na primeira vez.
                    var titulo = titulos[c] || '';
                    if (cel.getAttribute('data-rotulo') !== titulo) { cel.setAttribute('data-rotulo', titulo); cel.setAttribute('data-cel-auto', ''); }
                }
            }
        }
    }

    // ── 5. TÍTULO REPETIDO ─────────────────────────────────────────────────
    // A barra do topo já mostra o nome da tela. Quando o <h1> da tela diz a mesma coisa, ele some no
    // celular; quando diz outra (o nome do cliente, por exemplo), fica.
    function prepararTitulo() {
        var barra = document.querySelector('[data-titulo]');
        var h1 = document.querySelector('.conteudo h1');
        if (!barra || !h1) return;
        var igual = h1.textContent.trim().toLowerCase() === barra.textContent.trim().toLowerCase();
        if (igual !== h1.classList.contains('cel-repetido')) h1.classList.toggle('cel-repetido', igual);
    }

    // ── 6. A CADA MUDANÇA NA TELA ──────────────────────────────────────────
    // O observador reaplica os encaixes quando o Vue põe, tira ou troca algo dentro de #raiz (filhos e
    // textos). O que as funções acima mudam em classe/atributo não o acorda de novo; o botão "Filtros"
    // inserido acorda uma vez e a segunda passada não acha nada para fazer.
    var agendado = false;
    function preparar() {
        agendado = false;
        prepararFiltros();
        prepararTabelas();
        prepararTitulo();
        for (var i = 0; i < melhorias.length; i++) {
            try { melhorias[i](raiz, ehCelular()); } catch (e) { console.error(e); }
        }
    }
    function agendar() { if (!agendado) { agendado = true; requestAnimationFrame(preparar); } }
    if (raiz) new MutationObserver(agendar).observe(raiz, { childList: true, subtree: true, characterData: true });
    agendar();

    // ── ENCAIXE PARA AS TELAS ──────────────────────────────────────────────
    window.VantiaCelular = {
        ehCelular: ehCelular,
        /** Registra fn(raiz, ehCelular) para rodar a cada mudança na tela. Tem de poder rodar várias vezes. */
        melhorar: function (fn) { melhorias.push(fn); agendar(); },
        /** Pede à casca que feche a gaveta do menu. */
        fecharMenu: fecharMenu,
    };
})();
