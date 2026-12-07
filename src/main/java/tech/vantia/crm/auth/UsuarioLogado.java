package tech.vantia.crm.auth;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import tech.vantia.crm.usuario.Papel;

import java.util.List;

/**
 * Quem está logado nesta requisição. Montado pelo {@link JwtFilter} a partir do banco, não só do token.
 * equipe: para gestor com time, os ids que ele enxerga (ele + a equipe); nulo = sem restrição de time.
 * suporteVantia: nome de quem da Vantia está usando a conta como suporte ("entrar como"); nulo = a própria pessoa.
 * plataforma: é da equipe Vantia (vê a área Vantia Tech).
 */
public record UsuarioLogado(Long id, Long empresaId, Papel papel, String nome, String email, List<Long> equipe,
                            String suporteVantia, boolean plataforma) {

    public UsuarioLogado(Long id, Long empresaId, Papel papel, String nome, String email) {
        this(id, empresaId, papel, nome, email, null, null, false);
    }

    public UsuarioLogado(Long id, Long empresaId, Papel papel, String nome, String email, List<Long> equipe) {
        this(id, empresaId, papel, nome, email, equipe, null, false);
    }

    public static UsuarioLogado atual() {
        Authentication a = SecurityContextHolder.getContext().getAuthentication();
        if (a != null && a.getPrincipal() instanceof UsuarioLogado u) return u;
        throw new IllegalStateException("Sem usuário logado");
    }

    public boolean isAdmin() {
        return papel == Papel.ADMIN;
    }
}
