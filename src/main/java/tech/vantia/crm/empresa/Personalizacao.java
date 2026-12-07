package tech.vantia.crm.empresa;

import java.util.*;

/**
 * Como o CRM aparece para uma empresa cliente: módulos do menu que ela não usa, nome e
 * visibilidade dos campos da oportunidade e as opções do campo "Tipo". É só apresentação:
 * os dados continuam aceitos pela API (uma integração pode mandar mensalidade mesmo escondida).
 */
public record Personalizacao(Set<String> modulosDesligados, Map<String, Campo> campos, List<String> tipos) {

    public record Campo(boolean visivel, String rotulo) { }

    /** Módulos que podem ser desligados (as chaves são as rotas do menu; "leads" = prospecção). */
    public static final Map<String, String> MODULOS = new LinkedHashMap<>();
    /** Campos fixos da oportunidade que podem ser renomeados/escondidos, com o rótulo original. */
    public static final Map<String, String> CAMPOS = new LinkedHashMap<>();
    public static final List<String> TIPOS_PADRAO = List.of("Nova venda", "Upgrade", "Renovação", "Downgrade", "Migração", "Outro");
    static {
        MODULOS.put("relacionamento", "Relacionamento (carteira e contatos)");
        MODULOS.put("conversas", "Conversas (WhatsApp e e-mail)");
        MODULOS.put("agenda", "Agenda");
        MODULOS.put("portfolio", "Portfólio de produtos");
        MODULOS.put("leads", "Leads (prospecção)");
        CAMPOS.put("produto", "Produto");
        CAMPOS.put("tipo", "Tipo");
        CAMPOS.put("mensalidade", "Mensalidade");
        CAMPOS.put("instalacao", "Instalação");
        CAMPOS.put("valor", "Valor total");
    }

    public static Personalizacao padrao() {
        return new Personalizacao(Set.of(), Map.of(), List.of()).normalizada();
    }

    /** Atalho para os modelos: campos escondidos e rótulos trocados (o resto fica no padrão). */
    static Personalizacao de(Set<String> desligados, List<String> escondidos, Map<String, String> rotulos, List<String> tipos) {
        Map<String, Campo> c = new HashMap<>();
        CAMPOS.forEach((k, v) -> c.put(k, new Campo(!escondidos.contains(k), rotulos.getOrDefault(k, v))));
        return new Personalizacao(desligados, c, tipos).normalizada();
    }

    /** Completa o que faltar com o padrão e corta o que não vale. Nunca lança erro por chave desconhecida. */
    public Personalizacao normalizada() {
        Set<String> mods = new TreeSet<>();
        if (modulosDesligados != null) modulosDesligados.stream().filter(MODULOS::containsKey).forEach(mods::add);
        Map<String, Campo> cs = new LinkedHashMap<>();
        CAMPOS.forEach((k, original) -> {
            Campo c = campos == null ? null : campos.get(k);
            String rot = c == null || c.rotulo() == null || c.rotulo().isBlank() ? original : c.rotulo().trim();
            if (rot.length() > 40) rot = rot.substring(0, 40);
            // O valor sempre aparece: é ele que soma no funil, na previsão e nas metas.
            boolean vis = "valor".equals(k) || c == null || c.visivel();
            cs.put(k, new Campo(vis, rot));
        });
        List<String> ts = new ArrayList<>();
        if (tipos != null) {
            Set<String> vistos = new HashSet<>();
            for (String t : tipos) {
                if (t == null || t.isBlank()) continue;
                String x = t.trim().length() > 30 ? t.trim().substring(0, 30) : t.trim();
                if (vistos.add(x.toLowerCase()) && ts.size() < 20) ts.add(x);
            }
        }
        if (ts.isEmpty()) ts.addAll(TIPOS_PADRAO);
        return new Personalizacao(mods, cs, ts);
    }
}
