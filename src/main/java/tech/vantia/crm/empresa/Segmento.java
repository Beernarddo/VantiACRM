package tech.vantia.crm.empresa;

import java.util.*;

/**
 * Modelos de partida por tipo de negócio. Escolhido na criação da conta (ou depois, em
 * Configurações › Personalização): monta o menu, os campos, as etapas do funil e os motivos de perda.
 * Tudo continua editável depois.
 */
public enum Segmento {

    ASSINATURA("Assinatura / recorrente", "Telecom, internet, software, academias: mensalidade + instalação.",
            Personalizacao.padrao(),
            etapas("Prospecção", 10, "Qualificação", 25, "Proposta", 50, "Negociação", 75),
            List.of("Preço", "Escolheu concorrente", "Sem orçamento", "Sem resposta", "Não era o momento", "Produto não atende")),

    ECOMMERCE("E-commerce / varejo", "Loja virtual ou física: orçamentos e pedidos, sem carteira de relacionamento.",
            Personalizacao.de(Set.of("relacionamento"), List.of("mensalidade", "instalacao"),
                    Map.of("tipo", "Canal", "valor", "Valor do pedido"),
                    List.of("Loja virtual", "WhatsApp", "Instagram", "Marketplace", "Loja física", "Telefone")),
            etapas("Novo contato", 10, "Orçamento enviado", 40, "Negociação", 60, "Aguardando pagamento", 85),
            List.of("Preço", "Frete caro", "Prazo de entrega", "Comprou em outra loja", "Sem estoque", "Desistiu da compra", "Sem resposta")),

    SERVICOS("Serviços B2B", "Consultorias, agências, prestadores: projeto com implantação e parte recorrente.",
            Personalizacao.de(Set.of(), List.of(),
                    Map.of("mensalidade", "Recorrente mensal", "instalacao", "Implantação"),
                    List.of("Novo cliente", "Expansão", "Renovação", "Projeto pontual")),
            etapas("Diagnóstico", 15, "Proposta", 40, "Negociação", 65, "Contrato", 85),
            List.of("Preço", "Escolheu concorrente", "Sem orçamento", "Projeto adiado", "Escopo não atendido", "Sem resposta")),

    GENERICO("Outro tipo de negócio", "Funil simples: só o valor da venda. Você ajusta o resto depois.",
            Personalizacao.de(Set.of(), List.of("mensalidade", "instalacao", "tipo"), Map.of("valor", "Valor"), List.of()),
            etapas("Contato", 10, "Proposta", 40, "Negociação", 70),
            List.of("Preço", "Escolheu concorrente", "Sem interesse", "Sem resposta", "Outro"));

    public record Etapa(String nome, int probabilidade) { }
    public record Info(String codigo, String nome, String descricao, List<String> etapas) { }

    private final String nome;
    private final String descricao;
    private final Personalizacao personalizacao;
    private final List<Etapa> etapas;
    private final List<String> motivosPerda;

    Segmento(String nome, String descricao, Personalizacao p, List<Etapa> etapas, List<String> motivos) {
        this.nome = nome;
        this.descricao = descricao;
        this.personalizacao = p;
        this.etapas = etapas;
        this.motivosPerda = motivos;
    }

    private static List<Etapa> etapas(Object... pares) {
        List<Etapa> l = new ArrayList<>();
        for (int i = 0; i < pares.length; i += 2) l.add(new Etapa((String) pares[i], (Integer) pares[i + 1]));
        return List.copyOf(l);
    }

    /** Código do cadastro: vazio = ASSINATURA (o desenho original do Vantia); desconhecido = null. */
    public static Segmento de(String codigo) {
        if (codigo == null || codigo.isBlank()) return ASSINATURA;
        try { return valueOf(codigo.trim().toUpperCase()); } catch (IllegalArgumentException e) { return null; }
    }

    public Info info() { return new Info(name(), nome, descricao, etapas.stream().map(Etapa::nome).toList()); }
    public String nome() { return nome; }
    public Personalizacao personalizacao() { return personalizacao; }
    public List<Etapa> etapas() { return etapas; }
    public List<String> motivosPerda() { return motivosPerda; }
}
