package tech.vantia.crm.canal;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Fala com a API oficial do WhatsApp (Cloud API da Meta). Texto livre só vale até 24 h depois da
 * última mensagem do cliente; fora disso, a Meta exige um modelo aprovado (template).
 */
@Component
public class WhatsappCliente {

    public record Envio(String idExterno, String erro) { }

    private static final ObjectMapper JSON = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    private final String base;

    public WhatsappCliente(@Value("${vantia.whatsapp.api-url}") String base) {
        this.base = base.replaceAll("/+$", "");
    }

    public Envio texto(CanalService.Whatsapp cfg, String para, String texto) {
        Map<String, Object> corpo = new LinkedHashMap<>();
        corpo.put("messaging_product", "whatsapp");
        corpo.put("recipient_type", "individual");
        corpo.put("to", para);
        corpo.put("type", "text");
        corpo.put("text", Map.of("preview_url", true, "body", texto));
        return enviar(cfg, corpo);
    }

    /** Modelo aprovado na Meta (para começar conversa ou depois de 24 h). Sem variáveis. */
    public Envio modelo(CanalService.Whatsapp cfg, String para, String nome, String idioma) {
        Map<String, Object> corpo = new LinkedHashMap<>();
        corpo.put("messaging_product", "whatsapp");
        corpo.put("to", para);
        corpo.put("type", "template");
        corpo.put("template", Map.of("name", nome, "language", Map.of("code", idioma == null ? "pt_BR" : idioma)));
        return enviar(cfg, corpo);
    }

    /** Confere o token: devolve o número de exibição ou lança erro com a mensagem da Meta. */
    public String conferir(CanalService.Whatsapp cfg) {
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(base + "/" + cfg.phoneNumberId() + "?fields=display_phone_number,verified_name"))
                    .header("Authorization", "Bearer " + cfg.token()).timeout(Duration.ofSeconds(15)).GET().build();
            HttpResponse<String> r = http.send(req, HttpResponse.BodyHandlers.ofString());
            JsonNode j = JSON.readTree(r.body());
            if (r.statusCode() >= 300) throw new IllegalStateException(erroDa(j, r.statusCode()));
            return j.path("display_phone_number").asText("") + (j.hasNonNull("verified_name") ? " · " + j.get("verified_name").asText() : "");
        } catch (IllegalStateException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException("Sem resposta da Meta: " + e.getMessage());
        }
    }

    private Envio enviar(CanalService.Whatsapp cfg, Map<String, Object> corpo) {
        try {
            HttpRequest req = HttpRequest.newBuilder(URI.create(base + "/" + cfg.phoneNumberId() + "/messages"))
                    .header("Authorization", "Bearer " + cfg.token())
                    .header("Content-Type", "application/json")
                    .timeout(Duration.ofSeconds(20))
                    .POST(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(corpo)))
                    .build();
            HttpResponse<String> r = http.send(req, HttpResponse.BodyHandlers.ofString());
            JsonNode j = JSON.readTree(r.body() == null || r.body().isBlank() ? "{}" : r.body());
            if (r.statusCode() >= 300) return new Envio(null, erroDa(j, r.statusCode()));
            return new Envio(j.path("messages").path(0).path("id").asText(null), null);
        } catch (Exception e) {
            return new Envio(null, "Sem resposta da Meta: " + e.getMessage());
        }
    }

    private static String erroDa(JsonNode j, int status) {
        JsonNode e = j.path("error");
        int codigo = e.path("code").asInt(0);
        if (codigo == 131047 || codigo == 470) {
            return "Passaram 24 h desde a última mensagem do cliente: a Meta só deixa enviar um modelo aprovado.";
        }
        if (codigo == 190 || status == 401) return "Token do WhatsApp inválido ou vencido. Atualize em Configurações.";
        String m = e.path("error_data").path("details").asText(e.path("message").asText("erro " + status));
        return m.length() > 280 ? m.substring(0, 280) : m;
    }

    /** Confere a assinatura do webhook (X-Hub-Signature-256: sha256=HMAC do corpo com o App Secret). */
    public static boolean assinaturaValida(String appSecret, String corpo, String cabecalho) {
        if (appSecret == null || appSecret.isBlank()) return true; // sem App Secret cadastrado: não dá para conferir
        if (cabecalho == null || !cabecalho.startsWith("sha256=")) return false;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(appSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            String esperado = HexFormat.of().formatHex(mac.doFinal(corpo.getBytes(StandardCharsets.UTF_8)));
            return MessageDigest.isEqual(esperado.getBytes(StandardCharsets.UTF_8),
                    cabecalho.substring(7).toLowerCase().getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
            return false;
        }
    }

    /** Mensagem recebida ou mudança de status, já tirada do JSON da Meta. */
    public record Recebida(String de, String nome, String id, String texto, long quando) { }
    public record StatusMudou(String id, String status, String erro) { }
    public record Evento(List<Recebida> mensagens, List<StatusMudou> status) { }

    public static Evento ler(String corpo) {
        List<Recebida> msgs = new java.util.ArrayList<>();
        List<StatusMudou> sts = new java.util.ArrayList<>();
        try {
            JsonNode raiz = JSON.readTree(corpo);
            for (JsonNode entry : raiz.path("entry")) {
                for (JsonNode change : entry.path("changes")) {
                    JsonNode v = change.path("value");
                    Map<String, String> nomes = new java.util.HashMap<>();
                    for (JsonNode c : v.path("contacts")) nomes.put(c.path("wa_id").asText(), c.path("profile").path("name").asText(null));
                    for (JsonNode m : v.path("messages")) {
                        String tipo = m.path("type").asText();
                        String texto = switch (tipo) {
                            case "text" -> m.path("text").path("body").asText("");
                            case "button" -> m.path("button").path("text").asText("");
                            case "interactive" -> m.path("interactive").path("button_reply").path("title")
                                    .asText(m.path("interactive").path("list_reply").path("title").asText("[resposta]"));
                            case "image" -> "[imagem]" + legenda(m.path("image"));
                            case "document" -> "[documento]" + legenda(m.path("document"));
                            case "audio" -> "[áudio]";
                            case "video" -> "[vídeo]" + legenda(m.path("video"));
                            case "location" -> "[localização]";
                            case "sticker" -> "[figurinha]";
                            default -> "[" + tipo + "]";
                        };
                        String de = m.path("from").asText();
                        msgs.add(new Recebida(de, nomes.get(de), m.path("id").asText(), texto, m.path("timestamp").asLong(0)));
                    }
                    for (JsonNode s : v.path("statuses")) {
                        sts.add(new StatusMudou(s.path("id").asText(), s.path("status").asText(),
                                s.path("errors").path(0).path("title").asText(null)));
                    }
                }
            }
        } catch (Exception ignorado) {
            // corpo inválido: nada a fazer
        }
        return new Evento(msgs, sts);
    }

    private static String legenda(JsonNode n) {
        String c = n.path("caption").asText("");
        return c.isEmpty() ? "" : " " + c;
    }
}
