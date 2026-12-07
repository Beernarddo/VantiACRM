package tech.vantia.crm.auth;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * "Último acesso" de verdade: o login dura horas, então só o login não mostra quem está usando.
 * Cada requisição de uma pessoa marca o uso, no máximo uma gravação a cada 10 minutos por pessoa.
 * Alimenta o uso por conta no Console Vantia (quem entrou em 7 e 30 dias, contas paradas).
 */
@Component
public class RegistroDeUso {

    private static final long INTERVALO_MS = 10 * 60_000L;

    private final JdbcTemplate jdbc;
    private final Map<Long, Long> ultimaGravacao = new ConcurrentHashMap<>();

    public RegistroDeUso(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void marcar(long usuarioId) {
        long agora = System.currentTimeMillis();
        Long antes = ultimaGravacao.get(usuarioId);
        if (antes != null && agora - antes < INTERVALO_MS) return;
        ultimaGravacao.put(usuarioId, agora);
        try {
            jdbc.update("update usuarios set ultimo_acesso = ? where id = ?", Timestamp.valueOf(LocalDateTime.now()), usuarioId);
        } catch (Exception ignorado) {
            // Marcar uso nunca derruba a requisição.
        }
    }
}
