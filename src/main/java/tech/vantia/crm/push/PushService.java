package tech.vantia.crm.push;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.canal.MensagemService;
import tech.vantia.crm.comum.NegocioException;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Avisos no celular e no computador (Web Push), mesmo com o Vantia fechado: tarefa chegando na hora e
 * mensagem nova de cliente no WhatsApp. Cada pessoa liga em Meu perfil, por aparelho.
 * Lê e grava por JDBC porque o lembrete de tarefas roda para todas as empresas.
 */
@Service
public class PushService {

    private static final Logger LOG = LoggerFactory.getLogger(PushService.class);
    private static final ObjectMapper JSON = new ObjectMapper();

    public record Inscricao(String endpoint, Map<String, String> keys, String aparelho) { }
    public record Aviso(String titulo, String corpo, String link, String tag) { }

    private final JdbcTemplate jdbc;
    private final String contato;
    private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    private final ExecutorService envios = Executors.newFixedThreadPool(2, r -> {
        Thread t = new Thread(r, "web-push");
        t.setDaemon(true);
        return t;
    });
    private volatile WebPush.Chaves chaves;
    /** Último aviso montado por usuário (para os testes conferirem sem serviço de push de verdade). */
    private final Map<Long, Aviso> ultimo = Collections.synchronizedMap(new HashMap<>());

    public PushService(JdbcTemplate jdbc, @Value("${vantia.push.contato}") String contato) {
        this.jdbc = jdbc;
        this.contato = contato;
    }

    /** Chaves VAPID da plataforma: geradas uma vez e guardadas em plataforma_config. */
    public WebPush.Chaves chaves() {
        if (chaves != null) return chaves;
        synchronized (this) {
            if (chaves != null) return chaves;
            List<String> pri = jdbc.queryForList("select valor from plataforma_config where nome = 'vapid_privada'", String.class);
            List<String> pub = jdbc.queryForList("select valor from plataforma_config where nome = 'vapid_publica'", String.class);
            if (!pri.isEmpty() && !pub.isEmpty()) {
                chaves = WebPush.carregar(pri.get(0), pub.get(0));
            } else {
                WebPush.Chaves c = WebPush.gerar();
                jdbc.update("insert into plataforma_config (nome, valor) values ('vapid_privada', ?)", WebPush.privadaTexto(c));
                jdbc.update("insert into plataforma_config (nome, valor) values ('vapid_publica', ?)", c.publicaBase64());
                chaves = c;
            }
            return chaves;
        }
    }

    public String chavePublica() {
        return chaves().publicaBase64();
    }

    public void inscrever(Inscricao r) {
        if (r == null || r.endpoint() == null || !(r.endpoint().startsWith("https://") || r.endpoint().startsWith("http://127.0.0.1:")) || r.keys() == null
                || r.keys().get("p256dh") == null || r.keys().get("auth") == null) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Inscrição de aviso inválida.");
        }
        WebPush.deBruta(WebPush.deB64(r.keys().get("p256dh"))); // confere a chave
        UsuarioLogado eu = UsuarioLogado.atual();
        jdbc.update("delete from push_inscricoes where endpoint = ?", r.endpoint());
        jdbc.update("insert into push_inscricoes (empresa_id, usuario_id, endpoint, p256dh, auth, aparelho, criado_em) values (?,?,?,?,?,?,?)",
                eu.empresaId(), eu.id(), r.endpoint(), r.keys().get("p256dh"), r.keys().get("auth"),
                r.aparelho() == null ? null : r.aparelho().substring(0, Math.min(160, r.aparelho().length())),
                Timestamp.valueOf(LocalDateTime.now()));
    }

    public void remover(String endpoint) {
        UsuarioLogado eu = UsuarioLogado.atual();
        jdbc.update("delete from push_inscricoes where endpoint = ? and usuario_id = ?", endpoint, eu.id());
    }

    public int aparelhos() {
        Integer n = jdbc.queryForObject("select count(*) from push_inscricoes where usuario_id = ?", Integer.class, UsuarioLogado.atual().id());
        return n == null ? 0 : n;
    }

    public int teste() {
        UsuarioLogado eu = UsuarioLogado.atual();
        return enviar(eu.id(), new Aviso("Vantia CRM", "Avisos ligados neste aparelho, " + eu.nome().split(" ")[0] + ".", "#/visao-geral", "teste"));
    }

    /** Manda para todos os aparelhos da pessoa (em segundo plano). Devolve quantos aparelhos. */
    public int enviar(Long usuarioId, Aviso a) {
        ultimo.put(usuarioId, a);
        List<Map<String, Object>> subs = jdbc.queryForList("select id, endpoint, p256dh, auth from push_inscricoes where usuario_id = ?", usuarioId);
        if (subs.isEmpty()) return 0;
        byte[] conteudo;
        try {
            conteudo = JSON.writeValueAsBytes(a);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        for (Map<String, Object> s : subs) {
            envios.submit(() -> mandar((Long) s.get("id"), (String) s.get("endpoint"), (String) s.get("p256dh"), (String) s.get("auth"), conteudo));
        }
        return subs.size();
    }

    public Aviso ultimoPara(Long usuarioId) {
        return ultimo.get(usuarioId);
    }

    private void mandar(Long id, String endpoint, String p256dh, String auth, byte[] conteudo) {
        try {
            byte[] corpo = WebPush.cifrar(conteudo, WebPush.deB64(p256dh), WebPush.deB64(auth));
            HttpRequest req = HttpRequest.newBuilder(URI.create(endpoint))
                    .header("Authorization", WebPush.vapid(endpoint, chaves(), contato))
                    .header("Content-Encoding", "aes128gcm")
                    .header("Content-Type", "application/octet-stream")
                    .header("TTL", "86400")
                    .header("Urgency", "high")
                    .timeout(Duration.ofSeconds(15))
                    .POST(HttpRequest.BodyPublishers.ofByteArray(corpo)).build();
            HttpResponse<String> r = http.send(req, HttpResponse.BodyHandlers.ofString());
            // 404/410: o aparelho cancelou a inscrição (desinstalou, limpou o navegador).
            if (r.statusCode() == 404 || r.statusCode() == 410) jdbc.update("delete from push_inscricoes where id = ?", id);
            else if (r.statusCode() >= 300) LOG.warn("Push recusado ({}): {}", r.statusCode(), r.body());
        } catch (Exception e) {
            LOG.warn("Falha ao enviar aviso: {}", e.getMessage());
        }
    }

    // ---------- quando avisar ----------

    /** A cada minuto: tarefas com prazo nos próximos 10 minutos (ou que acabaram de vencer) e ainda não avisadas. */
    @Scheduled(cron = "${vantia.push.cron:0 * * * * *}")
    public void lembrarTarefas() {
        LocalDateTime agora = LocalDateTime.now();
        List<Map<String, Object>> tarefas = jdbc.queryForList("""
                select a.id, a.titulo, a.prazo, a.responsavel_id from atividades a
                where a.concluida = false and a.avisado_em is null and a.prazo is not null
                  and a.prazo between ? and ?
                  and exists (select 1 from push_inscricoes p where p.usuario_id = a.responsavel_id)""",
                Timestamp.valueOf(agora.minusMinutes(30)), Timestamp.valueOf(agora.plusMinutes(10)));
        for (Map<String, Object> t : tarefas) {
            LocalDateTime prazo = ((Timestamp) t.get("prazo")).toLocalDateTime();
            String quando = prazo.isAfter(agora) ? "às " + String.format("%02d:%02d", prazo.getHour(), prazo.getMinute()) : "agora";
            enviar(((Number) t.get("responsavel_id")).longValue(),
                    new Aviso("Tarefa " + quando, (String) t.get("titulo"), "#/agenda/hoje", "tarefa-" + t.get("id")));
            jdbc.update("update atividades set avisado_em = ? where id = ?", Timestamp.valueOf(agora), t.get("id"));
        }
    }

    /** Mensagem de cliente no WhatsApp: avisa o dono da conversa (ou a gestão, se ainda não tem dono). */
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT, fallbackExecution = true)
    public void mensagemRecebida(MensagemService.Recebida m) {
        List<Long> quem = m.usuarioId() != null ? List.of(m.usuarioId())
                : jdbc.queryForList("select id from usuarios where empresa_id = ? and ativo = true and papel in ('ADMIN','GESTOR')",
                Long.class, m.empresaId());
        String texto = m.texto().length() > 140 ? m.texto().substring(0, 140) + "…" : m.texto();
        for (Long u : quem) enviar(u, new Aviso(m.de() + " (WhatsApp)", texto, m.link(), "msg-" + m.link()));
    }

    static String b64(String s) {
        return Base64.getEncoder().encodeToString(s.getBytes(StandardCharsets.UTF_8));
    }
}
