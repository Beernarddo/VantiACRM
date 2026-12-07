package tech.vantia.crm.loja;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;

/** Lê o pedido de cada plataforma num formato só, e confere as assinaturas dos webhooks. */
public final class Pedidos {

    public enum Situacao { NOVO, PAGO, CANCELADO }

    public record Item(String nome, BigDecimal quantidade) { }

    public record Pedido(String id, String numero, BigDecimal total, Situacao situacao, String cliente, String email,
                         String telefone, List<Item> itens) {
        public String resumoItens() {
            List<String> l = new ArrayList<>();
            for (Item i : itens) l.add((i.quantidade() == null || i.quantidade().compareTo(BigDecimal.ONE) == 0 ? "" : i.quantidade().stripTrailingZeros().toPlainString() + "× ") + i.nome());
            return String.join(", ", l);
        }
    }

    private static final ObjectMapper JSON = new ObjectMapper();

    private Pedidos() { }

    public static JsonNode json(String corpo) {
        try {
            return JSON.readTree(corpo);
        } catch (Exception e) {
            throw new IllegalArgumentException("Corpo do aviso não é JSON.");
        }
    }

    /** Shopify: total_price, financial_status, cancelled_at, customer, line_items. */
    public static Pedido shopify(JsonNode o, String topico) {
        String fin = o.path("financial_status").asText("");
        Situacao s = "orders/cancelled".equals(topico) || o.hasNonNull("cancelled_at") || fin.equals("refunded") || fin.equals("voided")
                ? Situacao.CANCELADO : fin.equals("paid") || fin.equals("partially_refunded") ? Situacao.PAGO : Situacao.NOVO;
        JsonNode c = o.path("customer");
        String nome = (c.path("first_name").asText("") + " " + c.path("last_name").asText("")).trim();
        if (nome.isEmpty()) nome = o.path("billing_address").path("name").asText("");
        List<Item> itens = new ArrayList<>();
        for (JsonNode i : o.path("line_items")) itens.add(new Item(i.path("title").asText(i.path("name").asText("")), dec(i.path("quantity"))));
        return new Pedido(o.path("id").asText(), o.path("name").asText(o.path("order_number").asText()), dec(o.path("total_price")), s,
                vazio(nome), vazio(c.path("email").asText(o.path("email").asText(""))),
                vazio(c.path("phone").asText(o.path("phone").asText(o.path("billing_address").path("phone").asText("")))), itens);
    }

    /** WooCommerce: status, total, billing, line_items. */
    public static Pedido woocommerce(JsonNode o) {
        String st = o.path("status").asText("");
        Situacao s = switch (st) {
            case "processing", "completed" -> Situacao.PAGO;
            case "cancelled", "refunded", "failed", "trash" -> Situacao.CANCELADO;
            default -> Situacao.NOVO;
        };
        JsonNode b = o.path("billing");
        List<Item> itens = new ArrayList<>();
        for (JsonNode i : o.path("line_items")) itens.add(new Item(i.path("name").asText(""), dec(i.path("quantity"))));
        return new Pedido(o.path("id").asText(), "#" + o.path("number").asText(o.path("id").asText()), dec(o.path("total")), s,
                vazio((b.path("first_name").asText("") + " " + b.path("last_name").asText("")).trim()),
                vazio(b.path("email").asText("")), vazio(b.path("phone").asText("")), itens);
    }

    /** Nuvemshop (pedido buscado na API): payment_status, status, customer, products. */
    public static Pedido nuvemshop(JsonNode o) {
        String pag = o.path("payment_status").asText("");
        String st = o.path("status").asText("");
        Situacao s = st.equals("cancelled") || pag.equals("voided") || pag.equals("refunded") ? Situacao.CANCELADO
                : pag.equals("paid") ? Situacao.PAGO : Situacao.NOVO;
        JsonNode c = o.path("customer");
        List<Item> itens = new ArrayList<>();
        for (JsonNode i : o.path("products")) itens.add(new Item(i.path("name").asText(""), dec(i.path("quantity"))));
        return new Pedido(o.path("id").asText(), "#" + o.path("number").asText(o.path("id").asText()), dec(o.path("total")), s,
                vazio(c.path("name").asText(o.path("contact_name").asText(""))),
                vazio(c.path("email").asText(o.path("contact_email").asText(""))),
                vazio(c.path("phone").asText(o.path("contact_phone").asText(""))), itens);
    }

    /** Shopify e WooCommerce: base64(HMAC-SHA256(segredo, corpo)). Nuvemshop: hex. */
    public static boolean assinaturaValida(Loja.Plataforma p, String segredo, String corpo, String cabecalho) {
        if (segredo == null || segredo.isBlank() || cabecalho == null || cabecalho.isBlank()) return false;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(segredo.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            byte[] h = mac.doFinal(corpo.getBytes(StandardCharsets.UTF_8));
            String esperado = p == Loja.Plataforma.NUVEMSHOP ? HexFormat.of().formatHex(h) : Base64.getEncoder().encodeToString(h);
            String recebido = p == Loja.Plataforma.NUVEMSHOP ? cabecalho.trim().toLowerCase() : cabecalho.trim();
            return MessageDigest.isEqual(esperado.getBytes(StandardCharsets.UTF_8), recebido.getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) {
            return false;
        }
    }

    private static BigDecimal dec(JsonNode n) {
        try {
            return n == null || n.isMissingNode() || n.isNull() || n.asText().isBlank() ? BigDecimal.ZERO : new BigDecimal(n.asText());
        } catch (NumberFormatException e) {
            return BigDecimal.ZERO;
        }
    }

    private static String vazio(String s) {
        return s == null || s.isBlank() || s.equals("null") ? null : s.trim();
    }
}
