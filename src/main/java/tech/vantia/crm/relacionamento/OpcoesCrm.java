package tech.vantia.crm.relacionamento;

import java.util.List;
import java.util.Map;

/** Listas do relacionamento e do pós-venda (as mesmas do Nexo / CRM de origem). */
public final class OpcoesCrm {

    private OpcoesCrm() { }

    public static final List<String> TIPOS = List.of("WhatsApp", "E-mail", "Telefone", "Reunião pessoal");
    public static final List<String> MOTIVOS = List.of(
            "1-Oferta de Ampliação (Up-selling)", "2-Oferta de Mix de Produtos (Cross-selling)", "3-Renegociação",
            "4-Renovação", "5-Sem novas demandas nos próximos 6 meses", "6-Relacionamento/Rotina",
            "7-Concorrência", "8-Estrutura do cliente");
    public static final List<String> FAROIS = List.of("Verde", "Amarelo", "Vermelho", "Roxo");
    /** Periodicidade de contato -> dias. Passou disso sem contato = fora da periodicidade. */
    public static final Map<String, Integer> PERIODICIDADES = new java.util.LinkedHashMap<>();
    static {
        PERIODICIDADES.put("Diária", 1);
        PERIODICIDADES.put("Semanal", 7);
        PERIODICIDADES.put("Quinzenal", 15);
        PERIODICIDADES.put("Mensal", 30);
        PERIODICIDADES.put("Trimestral", 90);
    }

    public static Map<String, Object> todas() {
        return Map.of("tipos", TIPOS, "motivos", MOTIVOS, "farois", FAROIS,
                "periodicidades", List.copyOf(PERIODICIDADES.keySet()));
    }
}
