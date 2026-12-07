package tech.vantia.crm.comum;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

/**
 * Cifra segredos guardados no banco (token do WhatsApp, senha de SMTP, segredo da loja, 2FA).
 * AES-256-GCM com chave derivada de VANTIA_COFRE_CHAVE. Quem lê o banco sem a chave não usa os segredos.
 */
@Component
public class Cofre {

    private static final String PREFIXO = "v1:";
    private static final SecureRandom RANDOM = new SecureRandom();
    private final SecretKeySpec chave;

    public Cofre(@Value("${vantia.cofre.chave}") String segredo) {
        if (segredo == null || segredo.length() < 16) {
            throw new IllegalStateException("VANTIA_COFRE_CHAVE precisa ter pelo menos 16 caracteres");
        }
        try {
            byte[] k = MessageDigest.getInstance("SHA-256").digest(segredo.getBytes(StandardCharsets.UTF_8));
            this.chave = new SecretKeySpec(k, "AES");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    public String cifrar(String texto) {
        if (texto == null || texto.isEmpty()) return null;
        try {
            byte[] iv = new byte[12];
            RANDOM.nextBytes(iv);
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, chave, new GCMParameterSpec(128, iv));
            byte[] cifrado = c.doFinal(texto.getBytes(StandardCharsets.UTF_8));
            return PREFIXO + Base64.getEncoder().encodeToString(ByteBuffer.allocate(12 + cifrado.length).put(iv).put(cifrado).array());
        } catch (Exception e) {
            throw new IllegalStateException("Não foi possível cifrar.", e);
        }
    }

    public String decifrar(String guardado) {
        if (guardado == null || guardado.isEmpty()) return null;
        if (!guardado.startsWith(PREFIXO)) throw new IllegalStateException("Segredo em formato desconhecido.");
        try {
            byte[] tudo = Base64.getDecoder().decode(guardado.substring(PREFIXO.length()));
            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.DECRYPT_MODE, chave, new GCMParameterSpec(128, tudo, 0, 12));
            return new String(c.doFinal(tudo, 12, tudo.length - 12), StandardCharsets.UTF_8);
        } catch (Exception e) {
            throw new IllegalStateException("Não foi possível abrir o segredo (a chave do cofre mudou?).", e);
        }
    }

    /** Texto aleatório seguro para links e chaves (base64url, sem padding). */
    public static String aleatorio(int bytes) {
        byte[] b = new byte[bytes];
        RANDOM.nextBytes(b);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(b);
    }

    public static String sha256Hex(String s) {
        try {
            byte[] d = MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte x : d) sb.append(String.format("%02x", x));
            return sb.toString();
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
