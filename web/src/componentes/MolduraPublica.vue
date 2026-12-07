<!-- Moldura das telas sem login (entrar, criar conta, esqueci a senha): marca à esquerda, formulário à direita
     (a antiga moldura() de telas/publico.js). O conteúdo da tela vai no slot, dentro de .caixa.

         <MolduraPublica> <h1>Entrar</h1> ... </MolduraPublica> -->
<template>
    <div class="publico">
        <section class="publico-marca">
            <div class="nome"><img src="/img/simbolo-negativo.svg" alt=""> Vantia <span>CRM</span></div>
            <div>
                <h1>Sua equipe de vendas, <em>conectada</em> do primeiro contato ao fechamento.</h1>
                <p>Contatos, funil, atividades e equipe no mesmo lugar. Use sozinho ou ligado ao CRM que você já tem.</p>
            </div>
            <div class="pequeno" style="color:#A7ADB8">Vantia Tech</div>
        </section>
        <section class="publico-form">
            <div class="caixa"><slot /></div>
        </section>
    </div>
</template>
