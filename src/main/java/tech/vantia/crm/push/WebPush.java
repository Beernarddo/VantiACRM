package tech.vantia.crm.push;

import io.jsonwebtoken.Jwts;

import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.math.BigInteger;
import java.net.URI;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.*;
import java.util.Arrays;
import java.util.Base64;
import java.util.Date;

/**
 * Web Push padrão dos navegadores, sem biblioteca externa: chaves VAPID (RFC 8292) e conteúdo
 * cifrado com aes128gcm (RFC 8291 / RFC 8188). Funciona com Chrome, Edge, Firefox e Safari (iOS 16.4+
 * com o app instalado na tela inicial).
 */
public final class WebPush {

    public record Chaves(ECPrivateKey privada, ECPublicKey publica) {
        public byte[] publicaBruta() { return bruta(publica); }
        public String publicaBase64() { return b64(publicaBruta()); }
    }

    private static final SecureRandom RANDOM = new SecureRandom();

    private WebPush() { }

    public static Chaves gerar() {
        try {
            KeyPairGenerator g = KeyPairGenerator.getInstance("EC");
            g.initialize(new ECGenParameterSpec("secp256r1"), RANDOM);
            KeyPair kp = g.generateKeyPair();
            return new Chaves((ECPrivateKey) kp.getPrivate(), (ECPublicKey) kp.getPublic());
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** Guarda: privada em PKCS#8 base64; volta com {@link #carregar}. */
    public static String privadaTexto(Chaves c) {
        return Base64.getEncoder().encodeToString(c.privada().getEncoded());
    }

    public static Chaves carregar(String privadaPkcs8, String publicaB64) {
        try {
            KeyFactory kf = KeyFactory.getInstance("EC");
            ECPrivateKey pri = (ECPrivateKey) kf.generatePrivate(new PKCS8EncodedKeySpec(Base64.getDecoder().decode(privadaPkcs8)));
            return new Chaves(pri, deBruta(deB64(publicaB64)));
        } catch (Exception e) {
            throw new IllegalStateException("Chaves VAPID inválidas.", e);
        }
    }

    /** Ponto não comprimido: 0x04 || X(32) || Y(32). */
    public static byte[] bruta(ECPublicKey k) {
        byte[] x = fixo(k.getW().getAffineX()), y = fixo(k.getW().getAffineY());
        return ByteBuffer.allocate(65).put((byte) 4).put(x).put(y).array();
    }

    public static ECPublicKey deBruta(byte[] b) {
        try {
            if (b.length != 65 || b[0] != 4) throw new IllegalArgumentException("chave pública inválida");
            ECPoint p = new ECPoint(new BigInteger(1, Arrays.copyOfRange(b, 1, 33)), new BigInteger(1, Arrays.copyOfRange(b, 33, 65)));
            AlgorithmParameters ap = AlgorithmParameters.getInstance("EC");
            ap.init(new ECGenParameterSpec("secp256r1"));
            ECParameterSpec spec = ap.getParameterSpec(ECParameterSpec.class);
            return (ECPublicKey) KeyFactory.getInstance("EC").generatePublic(new ECPublicKeySpec(p, spec));
        } catch (Exception e) {
            throw new IllegalArgumentException("Chave do aparelho inválida.", e);
        }
    }

    /** Corpo cifrado (aes128gcm) para o aparelho com a chave p256dh e o segredo auth dados. */
    public static byte[] cifrar(byte[] conteudo, byte[] uaPublica, byte[] authSecret) {
        try {
            Chaves efemera = gerar();
            byte[] asPublica = efemera.publicaBruta();
            KeyAgreement ka = KeyAgreement.getInstance("ECDH");
            ka.init(efemera.privada());
            ka.doPhase(deBruta(uaPublica), true);
            byte[] ecdh = ka.generateSecret();

            byte[] prkKey = hmac(authSecret, ecdh);
            byte[] keyInfo = concat("WebPush: info".getBytes(StandardCharsets.US_ASCII), new byte[]{0}, uaPublica, asPublica);
            byte[] ikm = Arrays.copyOf(hmac(prkKey, concat(keyInfo, new byte[]{1})), 32);

            byte[] salt = new byte[16];
            RANDOM.nextBytes(salt);
            byte[] prk = hmac(salt, ikm);
            byte[] cek = Arrays.copyOf(hmac(prk, concat("Content-Encoding: aes128gcm".getBytes(StandardCharsets.US_ASCII), new byte[]{0, 1})), 16);
            byte[] nonce = Arrays.copyOf(hmac(prk, concat("Content-Encoding: nonce".getBytes(StandardCharsets.US_ASCII), new byte[]{0, 1})), 12);

            Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
            c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(cek, "AES"), new GCMParameterSpec(128, nonce));
            byte[] cifrado = c.doFinal(concat(conteudo, new byte[]{2})); // 0x02 = último registro, sem preenchimento

            return ByteBuffer.allocate(16 + 4 + 1 + asPublica.length + cifrado.length)
                    .put(salt).putInt(4096).put((byte) asPublica.length).put(asPublica).put(cifrado).array();
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(e);
        }
    }

    /** Cabeçalho Authorization (VAPID) para o serviço de push do endpoint. */
    public static String vapid(String endpoint, Chaves chaves, String contato) {
        URI u = URI.create(endpoint);
        String aud = u.getScheme() + "://" + u.getHost() + (u.getPort() > 0 ? ":" + u.getPort() : "");
        String jwt = Jwts.builder()
                .header().add("typ", "JWT").and()
                .audience().single(aud)
                .expiration(new Date(System.currentTimeMillis() + 12 * 3600_000L))
                .subject(contato)
                .signWith(chaves.privada(), Jwts.SIG.ES256)
                .compact();
        return "vapid t=" + jwt + ", k=" + chaves.publicaBase64();
    }

    static byte[] hmac(byte[] chave, byte[] dados) throws GeneralSecurityException {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(chave, "HmacSHA256"));
        return m.doFinal(dados);
    }

    static byte[] concat(byte[]... partes) {
        int n = 0;
        for (byte[] p : partes) n += p.length;
        ByteBuffer b = ByteBuffer.allocate(n);
        for (byte[] p : partes) b.put(p);
        return b.array();
    }

    private static byte[] fixo(BigInteger v) {
        byte[] b = v.toByteArray();
        if (b.length == 32) return b;
        byte[] r = new byte[32];
        if (b.length > 32) System.arraycopy(b, b.length - 32, r, 0, 32);
        else System.arraycopy(b, 0, r, 32 - b.length, b.length);
        return r;
    }

    public static String b64(byte[] b) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(b);
    }

    public static byte[] deB64(String s) {
        String t = s.replace('+', '-').replace('/', '_').replace("=", "");
        return Base64.getUrlDecoder().decode(t);
    }
}
