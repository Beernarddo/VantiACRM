// Vantia no celular: o comportamento que o CSS sozinho não resolve (par do /css/celular.css).
// Script comum, sem import, usado pelo CRM e pelo Console. Não conhece nenhuma tela: trabalha por
// seletor/atributo, então uma tela nova ganha tudo isto só de usar as mesmas classes ou os data-cel.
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
    // Quem abre e fecha é a casca (app.js / console.js). Aqui: Esc fecha, trocar de tela fecha e o botão
    // diz ao leitor de tela se o menu está aberto.
    function fecharMenu() { var app = document.querySelector('.app.menu-aberto'); if (app) app.classList.remove('menu-aberto'); sincronizarMenu(); }
    function sincronizarMenu() {
        var botao = document.querySelector('.abrir-menu');
        if (botao) botao.setAttribute('aria-expanded', String(!!document.querySelector('.app.menu-aberto')));
    }
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') fecharMenu(); });
    document.addEventListener('click', function () { setTimeout(sincronizarMenu, 0); });
    window.addEventListener('hashchange', fecharMenu);

    // ── 3. FILTROS RECOLHIDOS ──────────────────────────────────────────────
    // .cartao.filtros e qualquer [data-cel~="filtros"] ganham um botão "Filtros" como primeiro filho.
    // O botão existe sempre; fora do celular o CSS esconde e o bloco aparece inteiro.
    function prepararFiltros() {
        var blocos = document.querySelectorAll('.cartao.filtros, [data-cel~="filtros"]');
        for (var i = 0; i < blocos.length; i++) {
            var bloco = blocos[i];
            if (bloco.classList.contains('cel-filtros')) continue;
            var chave = rota() + ':' + i;
            var botao = document.createElement('button');
            botao.type = 'button';
            botao.className = 'cel-filtro-botao';
            botao.textContent = bloco.getAttribute('data-cel-titulo') || 'Filtros';
            bloco.classList.add('cel-filtros');
            bloco.classList.toggle('cel-aberto', !!filtrosAbertos[chave]);
            botao.setAttribute('aria-expanded', String(!!filtrosAbertos[chave]));
            botao.addEventListener('click', alternarFiltros.bind(null, bloco, botao, chave));
            bloco.insertBefore(botao, bloco.firstChild);
        }
    }
    function alternarFiltros(bloco, botao, chave) {
        var aberto = bloco.classList.toggle('cel-aberto');
        filtrosAbertos[chave] = aberto;
        botao.setAttribute('aria-expanded', String(aberto));
    }

    // ── 4. TABELA EM CARTÕES ───────────────────────────────────────────────
    // <table data-cel="cartoes">: cada célula recebe em data-rotulo o título da sua coluna, que o CSS
    // mostra ao lado do valor quando a linha vira cartão.
    function prepararTabelas() {
        var tabelas = document.querySelectorAll('table[data-cel~="cartoes"]');
        for (var t = 0; t < tabelas.length; t++) {
            var titulos = [].map.call(tabelas[t].querySelectorAll('thead th'), function (th) { return th.textContent.replace(/[▲▼]/g, '').trim(); });
            var linhas = tabelas[t].querySelectorAll('tbody tr');
            for (var l = 0; l < linhas.length; l++) {
                var celulas = linhas[l].children;
                for (var c = 0; c < celulas.length; c++) {
                    if (!celulas[c].hasAttribute('data-rotulo')) celulas[c].setAttribute('data-rotulo', titulos[c] || '');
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

    // ── 6. A CADA TELA DESENHADA ───────────────────────────────────────────
    // As telas são redesenhadas por inteiro; este observador reaplica os encaixes. Só olha filhos
    // (childList): o que as funções acima mudam em classe/atributo não o acorda de novo.
    var agendado = false;
    function preparar() {
        agendado = false;
        prepararFiltros();
        prepararTabelas();
        prepararTitulo();
        sincronizarMenu();
        for (var i = 0; i < melhorias.length; i++) {
            try { melhorias[i](raiz, ehCelular()); } catch (e) { console.error(e); }
        }
    }
    function agendar() { if (!agendado) { agendado = true; requestAnimationFrame(preparar); } }
    if (raiz) new MutationObserver(agendar).observe(raiz, { childList: true, subtree: true });
    agendar();

    // ── ENCAIXE PARA AS TELAS ──────────────────────────────────────────────
    window.VantiaCelular = {
        ehCelular: ehCelular,
        /** Registra fn(raiz, ehCelular) para rodar a cada tela desenhada. Tem de poder rodar várias vezes. */
        melhorar: function (fn) { melhorias.push(fn); agendar(); },
        fecharMenu: fecharMenu,
    };
})();
