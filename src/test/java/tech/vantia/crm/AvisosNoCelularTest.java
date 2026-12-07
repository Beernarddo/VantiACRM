package tech.vantia.crm;

import com.fasterxml.jackson.databind.JsonNode;
import com.sun.net.httpserver.HttpServer;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import tech.vantia.crm.push.PushService;
import tech.vantia.crm.push.WebPush;

import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import static org.assertj.core.api.Assertions.assertThat;

/** Avisos no aparelho: criptografia Web Push conferida decifrando como o navegador faria. */
class AvisosNoCelularTest extends ApiTeste {

    record Recebido(String path, String autorizacao, String codificacao, byte[] corpo) { }

    static final List<Recebido> RECEBIDOS = new CopyOnWriteArrayList<>();
    static final HttpServer SERVICO;
    static {
        try {
            SERVICO = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            SERVICO.createContext("/", t -> {
                RECEBIDOS.add(new Recebido(t.getRequestURI().getPath(), t.getRequestHeaders().getFirst("Authorization"),
                        t.getRequestHeaders().getFirst("Content-Encoding"), t.getRequestBody().readAllBytes()));
                t.sendResponseHeaders(t.getRequestURI().getPath().contains("sumiu") ? 410 : 201, -1);
                t.close();
            });
            SERVICO.start();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @AfterAll
    static void parar() {
        SERVICO.stop(0);
    }

    @Autowired PushService push;

    /** O lado do navegador (RFC 8291): decifra o corpo com a chave privada do aparelho. */
    static String decifrar(byte[] corpo, WebPush.Chaves aparelho, byte[] auth) throws Exception {
        ByteBuffer b = ByteBuffer.wrap(corpo);
        byte[] salt = new byte[16];
        b.get(salt);
        b.getInt();
        byte[] asPub = new byte[b.get()];
        b.get(asPub);
        byte[] cifrado = new byte[b.remaining()];
        b.get(cifrado);
        KeyAgreement ka = KeyAgreement.getInstance("ECDH");
        ka.init(aparelho.privada());
        ka.doPhase(WebPush.deBruta(asPub), true);
        byte[] ecdh = ka.generateSecret();
        byte[] prkKey = hmac(auth, ecdh);
        byte[] info = cat("WebPush: info".getBytes(StandardCharsets.US_ASCII), new byte[]{0}, aparelho.publicaBruta(), asPub, new byte[]{1});
        byte[] ikm = Arrays.copyOf(hmac(prkKey, info), 32);
        byte[] prk = hmac(salt, ikm);
        byte[] cek = Arrays.copyOf(hmac(prk, cat("Content-Encoding: aes128gcm".getBytes(StandardCharsets.US_ASCII), new byte[]{0, 1})), 16);
        byte[] nonce = Arrays.copyOf(hmac(prk, cat("Content-Encoding: nonce".getBytes(StandardCharsets.US_ASCII), new byte[]{0, 1})), 12);
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE, new SecretKeySpec(cek, "AES"), new GCMParameterSpec(128, nonce));
        byte[] claro = c.doFinal(cifrado);
        assertThat(claro[claro.length - 1]).isEqualTo((byte) 2);
        return new String(claro, 0, claro.length - 1, StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] k, byte[] d) throws Exception {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(k, "HmacSHA256"));
        return m.doFinal(d);
    }

    static byte[] cat(byte[]... p) {
        int n = 0;
        for (byte[] x : p) n += x.length;
        ByteBuffer b = ByteBuffer.allocate(n);
        for (byte[] x : p) b.put(x);
        return b.array();
    }

    private Recebido esperar(String trecho) throws Exception {
        for (int i = 0; i < 100; i++) {
            for (Recebido r : RECEBIDOS) if (r.path().contains(trecho)) return r;
            Thread.sleep(50);
        }
        throw new AssertionError("Nenhum aviso chegou em " + trecho);
    }

    @Test
    void criptografiaEVapid() throws Exception {
        WebPush.Chaves aparelho = WebPush.gerar();
        byte[] auth = new byte[16];
        new SecureRandom().nextBytes(auth);
        byte[] corpo = WebPush.cifrar("{\"titulo\":\"Olá\"}".getBytes(StandardCharsets.UTF_8), aparelho.publicaBruta(), auth);
        assertThat(decifrar(corpo, aparelho, auth)).isEqualTo("{\"titulo\":\"Olá\"}");

        WebPush.Chaves vapid = WebPush.gerar();
        String cab = WebPush.vapid("https://fcm.googleapis.com/fcm/send/abc", vapid, "mailto:suporte@vantia.tech");
        String jwt = cab.substring("vapid t=".length(), cab.indexOf(", k="));
        Claims c = Jwts.parser().verifyWith(vapid.publica()).build().parseSignedClaims(jwt).getPayload();
        String payload = new String(java.util.Base64.getUrlDecoder().decode(jwt.split("\\.")[1]), StandardCharsets.UTF_8);
        assertThat(payload).contains("\"aud\":\"https://fcm.googleapis.com\""); // texto, não lista (exigência do VAPID)
        assertThat(c.getSubject()).isEqualTo("mailto:suporte@vantia.tech");
        assertThat(cab).endsWith("k=" + vapid.publicaBase64());
        // Guardar e carregar as chaves dá as mesmas.
        WebPush.Chaves volta = WebPush.carregar(WebPush.privadaTexto(vapid), vapid.publicaBase64());
        assertThat(volta.publicaBase64()).isEqualTo(vapid.publicaBase64());
    }

    @Test
    void avisoDeTesteEDeTarefa() throws Exception {
        Conta a = novaConta("Avisos");
        JsonNode est = corpo(get("/api/push", a.token()));
        assertThat(est.get("chave").asText()).hasSize(87); // 65 bytes em base64url
        assertThat(est.get("aparelhos").asInt()).isZero();

        WebPush.Chaves aparelho = WebPush.gerar();
        byte[] auth = new byte[16];
        new SecureRandom().nextBytes(auth);
        String base = "http://127.0.0.1:" + SERVICO.getAddress().getPort();
        String endpoint = base + "/push/" + a.email().hashCode();
        Map<String, Object> insc = Map.of("endpoint", endpoint, "keys", Map.of("p256dh", aparelho.publicaBase64(), "auth", WebPush.b64(auth)),
                "aparelho", "Teste");
        assertThat(status(post("/api/push/inscricoes", a.token(), Map.of("endpoint", "http://malicioso.com/x", "keys", Map.of("p256dh", "x", "auth", "y"))))).isEqualTo(400);
        post("/api/push/inscricoes", a.token(), insc);
        post("/api/push/inscricoes", a.token(), insc); // de novo não duplica
        assertThat(corpo(get("/api/push", a.token())).get("aparelhos").asInt()).isEqualTo(1);

        assertThat(corpo(post("/api/push/teste", a.token(), null)).get("aparelhos").asInt()).isEqualTo(1);
        Recebido r = esperar("/push/" + a.email().hashCode());
        assertThat(r.codificacao()).isEqualTo("aes128gcm");
        assertThat(r.autorizacao()).startsWith("vapid t=").contains(", k=" + est.get("chave").asText());
        assertThat(decifrar(r.corpo(), aparelho, auth)).contains("Avisos ligados neste aparelho");
        RECEBIDOS.clear();

        // Tarefa daqui a 5 minutos: o lembrete sai uma vez só.
        String prazo = LocalDateTime.now().plusMinutes(5).format(DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss"));
        post("/api/atividades", a.token(), Map.of("tipo", "TAREFA", "titulo", "Ligar para a Padaria Central", "prazo", prazo));
        push.lembrarTarefas();
        push.lembrarTarefas();
        Recebido t = esperar("/push/" + a.email().hashCode());
        assertThat(decifrar(t.corpo(), aparelho, auth)).contains("Ligar para a Padaria Central").contains("Tarefa às");
        Thread.sleep(300);
        assertThat(RECEBIDOS).hasSize(1);

        // Aparelho que cancelou (410) sai da lista.
        Map<String, Object> velho = Map.of("endpoint", base + "/sumiu/" + a.email().hashCode(),
                "keys", Map.of("p256dh", aparelho.publicaBase64(), "auth", WebPush.b64(auth)));
        post("/api/push/inscricoes", a.token(), velho);
        assertThat(corpo(get("/api/push", a.token())).get("aparelhos").asInt()).isEqualTo(2);
        post("/api/push/teste", a.token(), null);
        for (int i = 0; i < 60 && corpo(get("/api/push", a.token())).get("aparelhos").asInt() != 1; i++) Thread.sleep(50);
        assertThat(corpo(get("/api/push", a.token())).get("aparelhos").asInt()).isEqualTo(1);
    }
}
