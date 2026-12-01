package tech.vantia.crm.auth;

import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** Bloqueia o login por e-mail depois de 5 senhas erradas em 15 minutos. */
@Component
public class LimiteDeTentativas {

    static final int MAXIMO = 5;
    static final Duration JANELA = Duration.ofMinutes(15);

    private final Map<String, Deque<Instant>> falhas = new ConcurrentHashMap<>();

    public boolean bloqueado(String chave) {
        Deque<Instant> f = falhas.get(chave);
        if (f == null) return false;
        synchronized (f) {
            limpar(f);
            return f.size() >= MAXIMO;
        }
    }

    public void registrarFalha(String chave) {
        Deque<Instant> f = falhas.computeIfAbsent(chave, k -> new ArrayDeque<>());
        synchronized (f) {
            limpar(f);
            f.addLast(Instant.now());
        }
    }

    public void limparFalhas(String chave) {
        falhas.remove(chave);
    }

    private static void limpar(Deque<Instant> f) {
        Instant corte = Instant.now().minus(JANELA);
        while (!f.isEmpty() && f.peekFirst().isBefore(corte)) f.removeFirst();
    }
}
