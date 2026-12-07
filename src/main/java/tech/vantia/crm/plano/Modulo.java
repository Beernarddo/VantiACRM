package tech.vantia.crm.plano;

import java.util.List;

/**
 * Módulos que a Vantia vende (liberados pelo plano ou avulsos). O que fica fora daqui é a base que
 * todo cliente tem: CRM, funil, pipeline, relacionamento, agenda, equipe, chat interno e relatórios.
 * prefixos = rotas da API que só funcionam com o módulo liberado.
 */
public enum Modulo {

    LEADS("leads", "Leads e prospecção", "Cadastro de leads, rodízio automático e pontuação.",
            List.of("/api/leads", "/api/distribuicao")),
    WHATSAPP("whatsapp", "WhatsApp e e-mail", "Conversas com clientes pelo WhatsApp oficial e e-mail enviado pelo Vantia.",
            List.of("/api/canais", "/api/mensagens")),
    LOJAS("lojas", "Lojas virtuais", "Pedidos da Shopify, WooCommerce e Nuvemshop entram no funil.",
            List.of("/api/lojas")),
    PREVISAO("previsao", "Previsão de vendas", "Previsão do mês com ajuste do gestor e inspeção do pipeline.",
            List.of("/api/previsao", "/api/relatorios/inspecao")),
    AUTOMACOES("automacoes", "Automações", "Regras que criam tarefas, trocam responsável e mudam etapa sozinhas.",
            List.of("/api/automacoes")),
    PROPOSTAS("propostas", "Portfólio e propostas", "Produtos, tabelas de preço, proposta em PDF e aprovação de desconto.",
            List.of("/api/produtos", "/api/tabelas-preco", "/api/aprovacoes")),
    METAS("metas", "Metas e ranking", "Metas por vendedor e ranking da equipe.",
            List.of("/api/metas")),
    INTEGRACOES("integracoes", "API e planilhas", "Chave de API para integrar outros sistemas e importação de planilhas.",
            List.of("/api/integracao/", "/api/chaves", "/api/importacao"));

    private final String chave;
    private final String nome;
    private final String descricao;
    private final List<String> prefixos;

    Modulo(String chave, String nome, String descricao, List<String> prefixos) {
        this.chave = chave;
        this.nome = nome;
        this.descricao = descricao;
        this.prefixos = prefixos;
    }

    public String chave() { return chave; }
    public String nome() { return nome; }
    public String descricao() { return descricao; }

    /** Módulo exigido por uma rota da API (null = base, liberada para todos). */
    public static Modulo daRota(String uri) {
        // Itens, proposta e aprovação ficam dentro de /api/oportunidades/{id}/...
        if (uri.startsWith("/api/oportunidades/") && (uri.endsWith("/itens") || uri.endsWith("/proposta") || uri.endsWith("/aprovacao"))) {
            return PROPOSTAS;
        }
        if (uri.equals("/api/mensagens/estado")) return null; // responde "desligado" em vez de bloquear
        for (Modulo m : values()) for (String p : m.prefixos) if (uri.startsWith(p)) return m;
        return null;
    }

    public static Modulo daChave(String chave) {
        for (Modulo m : values()) if (m.chave.equals(chave)) return m;
        return null;
    }
}
