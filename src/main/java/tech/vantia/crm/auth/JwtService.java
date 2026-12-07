package tech.vantia.crm.auth;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Date;

@Service
public class JwtService {

    private final SecretKey chave;
    private final long expiracaoMs;

    public JwtService(@Value("${vantia.jwt.secret}") String segredo,
                      @Value("${vantia.jwt.expiracao-horas}") long horas) {
        byte[] bytes = segredo.getBytes(StandardCharsets.UTF_8);
        if (bytes.length < 32) {
            throw new IllegalStateException("VANTIA_JWT_SECRET precisa ter pelo menos 32 caracteres");
        }
        this.chave = Keys.hmacShaKeyFor(bytes);
        this.expiracaoMs = horas * 3600_000L;
    }

    public String gerar(Long usuarioId, Long empresaId) {
        return Jwts.builder()
                .subject(String.valueOf(usuarioId))
                .claim("emp", empresaId)
                .issuedAt(new Date())
                .expiration(new Date(System.currentTimeMillis() + expiracaoMs))
                .signWith(chave)
                .compact();
    }

    /** Sessão de suporte: alguém da Vantia usando a conta do cliente. Vale 1 hora. */
    public String gerarSuporte(Long usuarioId, Long empresaId, Long suporteId, String suporteNome) {
        return Jwts.builder()
                .subject(String.valueOf(usuarioId))
                .claim("emp", empresaId)
                .claim("sup", suporteId)
                .claim("supNome", suporteNome)
                .issuedAt(new Date())
                .expiration(new Date(System.currentTimeMillis() + 3600_000L))
                .signWith(chave)
                .compact();
    }

    /** Passo intermediário do login com verificação em duas etapas: só serve para mandar o código (5 min). */
    public String gerarDesafio(Long usuarioId) {
        return Jwts.builder()
                .subject(String.valueOf(usuarioId))
                .claim("etapa", "2fa")
                .issuedAt(new Date())
                .expiration(new Date(System.currentTimeMillis() + 300_000L))
                .signWith(chave)
                .compact();
    }

    /** Id do usuário de um desafio de 2 etapas válido; lança exceção se não for um. */
    public long lerDesafio(String token) {
        Claims c = ler(token);
        if (!"2fa".equals(c.get("etapa"))) throw new IllegalArgumentException("não é desafio");
        return Long.parseLong(c.getSubject());
    }

    /** Sessão do Console Vantia (equipe da Vantia, fora das empresas). */
    public String gerarOperador(Long operadorId) {
        return Jwts.builder().subject(String.valueOf(operadorId)).claim("op", true)
                .issuedAt(new Date()).expiration(new Date(System.currentTimeMillis() + expiracaoMs)).signWith(chave).compact();
    }

    /** Passo intermediário do login do Console (etapa = "op-2fa" ou "op-configurar"), vale 10 minutos. */
    public String gerarEtapaOperador(Long operadorId, String etapa) {
        return Jwts.builder().subject(String.valueOf(operadorId)).claim("etapa", etapa)
                .issuedAt(new Date()).expiration(new Date(System.currentTimeMillis() + 600_000L)).signWith(chave).compact();
    }

    public long lerEtapaOperador(String token, String etapa) {
        Claims c = ler(token);
        if (!etapa.equals(c.get("etapa"))) throw new IllegalArgumentException("etapa errada");
        return Long.parseLong(c.getSubject());
    }

    /** Lança exceção se o token for inválido ou estiver vencido. */
    public Claims ler(String token) {
        return Jwts.parser().verifyWith(chave).build().parseSignedClaims(token).getPayload();
    }
}
