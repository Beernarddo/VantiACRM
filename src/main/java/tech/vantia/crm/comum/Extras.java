package tech.vantia.crm.comum;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.LinkedHashMap;
import java.util.Map;

/** Lê o JSON de campos personalizados para as respostas da API ({"<id do campo>": valor}). */
public final class Extras {

    private static final ObjectMapper JSON = new ObjectMapper();

    private Extras() { }

    public static Map<String, Object> ler(String json) {
        if (json == null || json.isBlank()) return Map.of();
        try {
            return JSON.readValue(json, new TypeReference<LinkedHashMap<String, Object>>() { });
        } catch (Exception e) {
            return Map.of();
        }
    }
}
