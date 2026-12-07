package tech.vantia.crm.console;

import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

/** Pessoa da equipe Vantia logada no Console (não pertence a nenhuma empresa cliente). */
public record OperadorLogado(Long id, String nome, String email) {

    public static OperadorLogado atual() {
        Authentication a = SecurityContextHolder.getContext().getAuthentication();
        if (a != null && a.getPrincipal() instanceof OperadorLogado o) return o;
        throw new IllegalStateException("Sem operador logado");
    }
}
