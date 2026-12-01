package tech.vantia.crm.auth;

import org.springframework.http.HttpStatus;
import tech.vantia.crm.comum.NegocioException;

import java.security.SecureRandom;

public final class SenhaPolitica {

    public static final int MINIMO = 8;
    /** Sem 0/O, 1/l/I: a senha provisória é lida e digitada por gente. */
    private static final String ALFABETO = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    private static final SecureRandom RANDOM = new SecureRandom();

    private SenhaPolitica() { }

    public static void validar(String senha) {
        if (senha == null || senha.length() < MINIMO) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "A senha precisa ter pelo menos " + MINIMO + " caracteres.");
        }
        if (senha.length() > 72) {
            // Limite do BCrypt: o que passa de 72 bytes é ignorado.
            throw new NegocioException(HttpStatus.BAD_REQUEST, "A senha pode ter no máximo 72 caracteres.");
        }
        if (senha.chars().allMatch(Character::isDigit) || senha.chars().allMatch(Character::isLetter)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Use letras e números na senha.");
        }
    }

    public static String provisoria() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 10; i++) sb.append(ALFABETO.charAt(RANDOM.nextInt(ALFABETO.length())));
        // Garante ao menos um dígito, para a provisória passar na própria regra.
        sb.setCharAt(RANDOM.nextInt(10), (char) ('2' + RANDOM.nextInt(8)));
        return sb.toString();
    }
}
