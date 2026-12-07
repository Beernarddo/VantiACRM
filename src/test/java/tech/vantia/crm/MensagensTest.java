package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tech.vantia.crm.comum.EmailService;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import static org.assertj.core.api.Assertions.assertThat;

/** WhatsApp (API da Meta simulada por um servidor local) e e-mail pelo Vantia. */
class MensagensTest extends ApiTeste {

    static final List<String> PEDIDOS = new CopyOnWriteArrayList<>();
    static final HttpServer META;
    static {
        try {
            META = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            META.createContext("/", t -> {
                String corpo = new String(t.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
                PEDIDOS.add(t.getRequestMethod() + " " + t.getRequestURI() + " " + t.getRequestHeaders().getFirst("Authorization") + " " + corpo);
                String resp;
                int status = 200;
                if (t.getRequestMethod().equals("GET")) resp = "{\"display_phone_number\":\"+55 11 4000-0000\",\"verified_name\":\"Loja Teste\"}";
                else if (corpo.contains("5511911112222")) { status = 400; resp = "{\"error\":{\"code\":131047,\"message\":\"Re-engagement\"}}"; }
                else resp = "{\"messages\":[{\"id\":\"wamid.TESTE" + PEDIDOS.size() + "\"}]}";
                byte[] b = resp.getBytes(StandardCharsets.UTF_8);
                t.getResponseHeaders().add("Content-Type", "application/json");
                t.sendResponseHeaders(status, b.length);
                t.getResponseBody().write(b);
                t.close();
            });
            META.start();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @DynamicPropertySource
    static void meta(DynamicPropertyRegistry r) {
        r.add("vantia.whatsapp.api-url", () -> "http://127.0.0.1:" + META.getAddress().getPort() + "/v21.0");
    }

    @AfterAll
    static void parar() {
        META.stop(0);
    }

    @Autowired EmailService emails;

    private static String assinar(String segredo, String corpo) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(segredo.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return "sha256=" + HexFormat.of().formatHex(mac.doFinal(corpo.getBytes(StandardCharsets.UTF_8)));
    }

    private int webhook(String url, String corpo, String assinatura) throws Exception {
        var b = org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post(url).contentType(MediaType.APPLICATION_JSON).content(corpo);
        if (assinatura != null) b.header("X-Hub-Signature-256", assinatura);
        return mvc.perform(b).andReturn().getResponse().getStatus();
    }

    @Test
    void whatsappDeIdaEVolta() throws Exception {
        Conta a = novaConta("ZapCo");
        Membro v = novoMembro(a.token(), "VENDEDOR");
        assertThat(status(post("/api/mensagens", a.token(), Map.of("canal", "WHATSAPP", "para", "11988887777", "texto", "oi")))).isEqualTo(409);
        assertThat(status(put("/api/canais/whatsapp", v.token(), Map.of("phoneNumberId", "123456", "token", "x")))).isEqualTo(403);

        JsonNode cfg = corpo(put("/api/canais/whatsapp", a.token(), Map.of("phoneNumberId", "123456", "token", "tok-secreto-1234",
                "appSecret", "segredo-do-app", "numero", "(11) 4000-0000")));
        String webhookUrl = cfg.get("webhookUrl").asText();
        String verify = cfg.get("verifyToken").asText();
        assertThat(webhookUrl).contains("/api/publico/whatsapp/");
        assertThat(corpo(get("/api/canais", a.token())).toString()).doesNotContain("tok-secreto-1234").contains("••••1234");
        // Salvar de novo sem o token mantém o antigo.
        put("/api/canais/whatsapp", a.token(), Map.of("phoneNumberId", "123456", "token", "", "numero", "(11) 4000-0000"));
        assertThat(corpo(post("/api/canais/WHATSAPP/testar", a.token(), null)).get("resultado").asText()).contains("Loja Teste");
        assertThat(PEDIDOS.get(PEDIDOS.size() - 1)).contains("Bearer tok-secreto-1234");

        long contato = id(post("/api/contatos", a.token(), Map.of("nome", "Maria Cliente", "celular", "(11) 98888-7777")));
        JsonNode env = corpo(post("/api/mensagens", a.token(), Map.of("canal", "WHATSAPP", "contatoId", contato, "texto", "Olá Maria!")));
        assertThat(env.get("status").asText()).isEqualTo("ENVIADA");
        assertThat(env.get("numero").asText()).isEqualTo("5511988887777");
        assertThat(PEDIDOS.get(PEDIDOS.size() - 1)).contains("/v21.0/123456/messages").contains("\"to\":\"5511988887777\"").contains("Olá Maria!");
        String wamid = PEDIDOS.size() > 0 ? "wamid.TESTE" + PEDIDOS.size() : null;

        // Fora da janela de 24 h a Meta recusa: fica registrado como falha, com explicação.
        JsonNode falha = corpo(post("/api/mensagens", a.token(), Map.of("canal", "WHATSAPP", "para", "(11) 91111-2222", "texto", "oi")));
        assertThat(falha.get("status").asText()).isEqualTo("FALHOU");
        assertThat(falha.get("erro").asText()).contains("24 h");

        // Webhook: verificação e recebimento (o número chega sem o 9, como às vezes a Meta manda).
        String path = webhookUrl.substring(webhookUrl.indexOf("/api/"));
        assertThat(mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get(path).param("hub.mode", "subscribe").param("hub.verify_token", verify).param("hub.challenge", "abc123"))
                .andReturn().getResponse().getContentAsString()).isEqualTo("abc123");
        assertThat(mvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get(path).param("hub.mode", "subscribe").param("hub.verify_token", "errado").param("hub.challenge", "x"))
                .andReturn().getResponse().getStatus()).isEqualTo(403);
        String recebido = """
                {"entry":[{"changes":[{"value":{"contacts":[{"wa_id":"551188887777","profile":{"name":"Maria"}}],
                 "messages":[{"from":"551188887777","id":"wamid.IN1","timestamp":"1700000000","type":"text","text":{"body":"Quero o plano anual"}}],
                 "statuses":[{"id":"%s","status":"delivered"}]}}]}]}""".formatted(wamid);
        assertThat(webhook(path, recebido, null)).isEqualTo(401);
        assertThat(webhook(path, recebido, "sha256=00")).isEqualTo(401);
        assertThat(webhook(path, recebido, assinar("segredo-do-app", recebido))).isEqualTo(200);
        assertThat(webhook(path, recebido, assinar("segredo-do-app", recebido))).isEqualTo(200); // reenvio não duplica
        assertThat(webhook("/api/publico/whatsapp/nao-existe", recebido, null)).isEqualTo(404);

        JsonNode conversas = corpo(get("/api/mensagens/conversas", a.token()));
        JsonNode maria = null;
        for (JsonNode c : conversas) if (c.get("numero").asText().equals("5511988887777")) maria = c;
        assertThat(maria).isNotNull();
        assertThat(maria.get("contato").get("nome").asText()).isEqualTo("Maria Cliente");
        assertThat(maria.get("naoLidas").asInt()).isEqualTo(1);
        assertThat(maria.get("ultimoTexto").asText()).isEqualTo("Quero o plano anual");
        assertThat(corpo(get("/api/notificacoes", a.token())).toString()).contains("MENSAGEM").contains("Quero o plano anual");
        // O vendedor não vê a conversa do administrador.
        assertThat(corpo(get("/api/mensagens/conversas", v.token())).toString()).doesNotContain("5511988887777");

        JsonNode thread = corpo(get("/api/mensagens/conversa?canal=WHATSAPP&numero=11988887777", a.token()));
        assertThat(thread.get("mensagens").size()).isEqualTo(2);
        assertThat(thread.get("mensagens").get(0).get("status").asText()).isEqualTo("ENTREGUE");
        assertThat(thread.get("podeTextoLivre").asBoolean()).isTrue(); // cliente escreveu agora: janela de 24 h aberta
        assertThat(corpo(get("/api/mensagens/conversas", a.token())).get(0).get("naoLidas").asInt()).isZero();
    }

    @Test
    void emailPeloVantia() throws Exception {
        Conta a = novaConta("MailCo");
        assertThat(status(post("/api/mensagens", a.token(), Map.of("canal", "EMAIL", "para", "c@x.com", "texto", "oi")))).isEqualTo(409);
        put("/api/canais/email", a.token(), Map.of("modo", "VANTIA", "nomeRemetente", "Comercial MailCo"));
        assertThat(status(post("/api/mensagens", a.token(), Map.of("canal", "EMAIL", "para", "invalido", "texto", "oi")))).isEqualTo(400);
        JsonNode m = corpo(post("/api/mensagens", a.token(), Map.of("canal", "EMAIL", "para", "Cliente@Empresa.com",
                "assunto", "Proposta", "texto", "Segue a proposta.")));
        assertThat(m.get("status").asText()).isEqualTo("SIMULADA");
        assertThat(m.get("numero").asText()).isEqualTo("cliente@empresa.com");
        EmailService.Simulado s = emails.simulados().stream().filter(x -> x.email().para().equals("Cliente@Empresa.com")).findFirst().orElseThrow();
        assertThat(s.email().responderPara()).isEqualTo(a.email());
        assertThat(s.email().nomeRemetente()).isEqualTo("Comercial MailCo");
        assertThat(status(put("/api/canais/email", a.token(), Map.of("modo", "PROPRIO", "host", "")))).isEqualTo(400);
    }
}
