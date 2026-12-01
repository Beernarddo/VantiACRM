package tech.vantia.crm.auth;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import tech.vantia.crm.usuario.Papel;

/** Quem está logado nesta requisição. Montado pelo {@link JwtFilter} a partir do banco, não só do token. */
public record UsuarioLogado(Long id, Long empresaId, Papel papel, String nome, String email) {

    public static UsuarioLogado atual() {
        Authentication a = SecurityContextHolder.getContext().getAuthentication();
        if (a != null && a.getPrincipal() instanceof UsuarioLogado u) return u;
        throw new IllegalStateException("Sem usuário logado");
    }

    public boolean isAdmin() {
        return papel == Papel.ADMIN;
    }
}
