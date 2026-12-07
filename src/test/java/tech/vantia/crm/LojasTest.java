package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** Pedidos de Shopify, WooCommerce e Nuvemshop viram oportunidades. */
class LojasTest extends ApiTeste {

    static final HttpServer NUVEM;
    static {
        try {
            NUVEM = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            NUVEM.createContext("/", t -> {
                boolean ok = "bearer tok-nuvem".equals(t.getRequestHeaders().getFirst("Authentication"))
                        && t.getRequestURI().getPath().equals("/v1/777/orders/555");
                String resp = ok ? """
                        {"id":555,"number":88,"total":"120.50","payment_status":"paid","status":"open",
                         "customer":{"name":"Ana Nuvem","email":"ana@nuvem.com","phone":"+55 21 97777-6666"},
                         "products":[{"name":"Caneca","quantity":"2"}]}""" : "{}";
                byte[] b = resp.getBytes(StandardCharsets.UTF_8);
                t.sendResponseHeaders(ok ? 200 : 404, b.length);
                t.getResponseBody().write(b);
                t.close();
            });
            NUVEM.start();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @DynamicPropertySource
    static void api(DynamicPropertyRegistry r) {
        r.add("vantia.nuvemshop.api-url", () -> "http://127.0.0.1:" + NUVEM.getAddress().getPort() + "/v1");
    }

    @AfterAll
    static void parar() {
        NUVEM.stop(0);
    }

    private static byte[] hmac(String segredo, String corpo) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(segredo.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return mac.doFinal(corpo.getBytes(StandardCharsets.UTF_8));
    }

    private int webhook(String url, String corpo, Map<String, String> cab) throws Exception {
        var b = MockMvcRequestBuilders.post(url).contentType(MediaType.APPLICATION_JSON).content(corpo);
        cab.forEach(b::header);
        return mvc.perform(b).andReturn().getResponse().getStatus();
    }

    private static String caminho(JsonNode loja) {
        String u = loja.get("webhookUrl").asText();
        return u.substring(u.indexOf("/api/"));
    }

    @Test
    void shopifyCriaGanhaECancela() throws Exception {
        Conta a = novaConta("LojaShop");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(post("/api/lojas", v.token(), Map.of("plataforma", "SHOPIFY", "nome", "x", "segredo", "s")))).isEqualTo(403);
        assertThat(status(post("/api/lojas", sup(a), Map.of("plataforma", "SHOPIFY", "nome", "Minha Shopify")))).isEqualTo(400);
        JsonNode loja = corpo(post("/api/lojas", sup(a), Map.of("plataforma", "SHOPIFY", "nome", "Minha Shopify",
                "segredo", "shpss_segredo", "responsavelId", v.id())));
        String url = caminho(loja);
        assertThat(corpo(get("/api/lojas", sup(a))).toString()).doesNotContain("shpss_segredo");

        String pedido = """
                {"id":4501,"name":"#1001","total_price":"259.90","financial_status":"pending","cancelled_at":null,
                 "customer":{"first_name":"Bruna","last_name":"Lima","email":"bruna@cliente.com","phone":"+5511977776666"},
                 "line_items":[{"title":"Kit presente","quantity":1},{"title":"Cartão","quantity":2}]}""";
        String ass = Base64.getEncoder().encodeToString(hmac("shpss_segredo", pedido));
        assertThat(webhook(url, pedido, Map.of("X-Shopify-Topic", "orders/create"))).isEqualTo(401);
        assertThat(webhook(url, pedido, Map.of("X-Shopify-Topic", "orders/create", "X-Shopify-Hmac-Sha256", "errada"))).isEqualTo(401);
        assertThat(webhook(url, pedido, Map.of("X-Shopify-Topic", "orders/create", "X-Shopify-Hmac-Sha256", ass))).isEqualTo(200);
        assertThat(webhook(url, pedido, Map.of("X-Shopify-Topic", "orders/updated", "X-Shopify-Hmac-Sha256", ass))).isEqualTo(200);

        JsonNode ops = corpo(get("/api/oportunidades?q=1001", a.token())).get("itens");
        assertThat(ops.size()).isEqualTo(1);
        JsonNode op = ops.get(0);
        assertThat(op.get("titulo").asText()).isEqualTo("Pedido #1001 · Bruna Lima");
        assertThat(op.get("valor").decimalValue()).isEqualByComparingTo("259.90");
        assertThat(op.get("origem").asText()).isEqualTo("Shopify");
        assertThat(op.get("responsavel").get("id").asLong()).isEqualTo(v.id());
        assertThat(op.get("contato").get("nome").asText()).isEqualTo("Bruna Lima");
        assertThat(op.get("status").asText()).isEqualTo("ABERTA");

        String pago = pedido.replace("\"pending\"", "\"paid\"");
        webhook(url, pago, Map.of("X-Shopify-Topic", "orders/paid", "X-Shopify-Hmac-Sha256", Base64.getEncoder().encodeToString(hmac("shpss_segredo", pago))));
        long id = op.get("id").asLong();
        assertThat(corpo(get("/api/oportunidades/" + id, a.token())).get("oportunidade").get("status").asText()).isEqualTo("GANHA");

        String cancelado = pago.replace("\"cancelled_at\":null", "\"cancelled_at\":\"2026-12-02T10:00:00-03:00\"");
        webhook(url, cancelado, Map.of("X-Shopify-Topic", "orders/cancelled", "X-Shopify-Hmac-Sha256", Base64.getEncoder().encodeToString(hmac("shpss_segredo", cancelado))));
        JsonNode fim = corpo(get("/api/oportunidades/" + id, a.token())).get("oportunidade");
        assertThat(fim.get("status").asText()).isEqualTo("PERDIDA");
        assertThat(fim.get("motivoPerda").asText()).isEqualTo("Pedido cancelado");

        JsonNode eventos = corpo(get("/api/lojas", sup(a))).get(0).get("eventos");
        assertThat(eventos.size()).isEqualTo(4);
        assertThat(eventos.get(0).get("resultado").asText()).isEqualTo("PERDIDA");
        assertThat(eventos.get(3).get("resultado").asText()).isEqualTo("CRIADA");
        assertThat(corpo(get("/api/lojas", sup(a))).get(0).get("pedidos").asInt()).isEqualTo(1);
    }

    @Test
    void wooCommerceENuvemshop() throws Exception {
        Conta a = novaConta("LojaWoo");
        long contato = id(post("/api/contatos", a.token(), Map.of("nome", "Carlos Já Cadastrado", "email", "carlos@cliente.com")));
        JsonNode woo = corpo(post("/api/lojas", sup(a), Map.of("plataforma", "WOOCOMMERCE", "nome", "Woo", "segredo", "wc-segredo",
                "ganharQuandoPago", false)));
        String url = caminho(woo);
        assertThat(webhook(url, "webhook_id=12", Map.of())).isEqualTo(200);
        String pedido = """
                {"id":9001,"number":"9001","status":"processing","total":"99.00",
                 "billing":{"first_name":"Carlos","last_name":"Souza","email":"CARLOS@cliente.com","phone":""},
                 "line_items":[{"name":"Camiseta","quantity":3}]}""";
        webhook(url, pedido, Map.of("X-WC-Webhook-Topic", "order.created",
                "X-WC-Webhook-Signature", Base64.getEncoder().encodeToString(hmac("wc-segredo", pedido))));
        JsonNode op = corpo(get("/api/oportunidades?q=9001", a.token())).get("itens").get(0);
        assertThat(op.get("contato").get("id").asLong()).isEqualTo(contato); // achou pelo e-mail, sem duplicar
        assertThat(op.get("status").asText()).isEqualTo("ABERTA"); // "ganhar quando pago" desligado

        assertThat(status(post("/api/lojas", sup(a), Map.of("plataforma", "NUVEMSHOP", "nome", "Nuvem", "segredo", "app-secret")))).isEqualTo(400);
        JsonNode nuvem = corpo(post("/api/lojas", sup(a), Map.of("plataforma", "NUVEMSHOP", "nome", "Nuvem", "segredo", "app-secret",
                "token", "tok-nuvem", "lojaId", "777")));
        String aviso = "{\"store_id\":777,\"event\":\"order/paid\",\"id\":555}";
        assertThat(webhook(caminho(nuvem), aviso, Map.of("x-linkedstore-hmac-sha256", HexFormat.of().formatHex(hmac("app-secret", aviso))))).isEqualTo(200);
        JsonNode n = corpo(get("/api/oportunidades?q=Ana Nuvem", a.token())).get("itens").get(0);
        assertThat(n.get("titulo").asText()).isEqualTo("Pedido #88 · Ana Nuvem");
        assertThat(n.get("valor").decimalValue()).isEqualByComparingTo("120.50");
        assertThat(n.get("status").asText()).isEqualTo("GANHA");

        // Pedido que a Nuvemshop não acha: fica registrado como erro, sem derrubar nada.
        String outro = "{\"store_id\":777,\"event\":\"order/created\",\"id\":999}";
        assertThat(webhook(caminho(nuvem), outro, Map.of("x-linkedstore-hmac-sha256", HexFormat.of().formatHex(hmac("app-secret", outro))))).isEqualTo(200);
        JsonNode lojas = corpo(get("/api/lojas", sup(a)));
        assertThat(lojas.toString()).contains("\"resultado\":\"ERRO\"").contains("404");

        // Outra empresa não vê nem mexe nas lojas desta.
        Conta b = novaConta("Outra");
        assertThat(corpo(get("/api/lojas", sup(b))).size()).isZero();
        assertThat(status(put("/api/lojas/" + woo.get("id").asLong(), sup(b), Map.of("nome", "x", "segredo", "y")))).isEqualTo(404);
    }
}
