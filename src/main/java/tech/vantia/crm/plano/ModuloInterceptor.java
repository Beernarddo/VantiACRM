package tech.vantia.crm.plano;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;
import tech.vantia.crm.auth.UsuarioLogado;

/**
 * Bloqueia no servidor o que o plano da conta não inclui (não é só esconder na tela): a rota de um
 * módulo não liberado responde 403 com a explicação.
 */
@Configuration
public class ModuloInterceptor implements HandlerInterceptor, WebMvcConfigurer {

    private final PlanoService planos;

    public ModuloInterceptor(PlanoService planos) {
        this.planos = planos;
    }

    @Override
    public void addInterceptors(InterceptorRegistry r) {
        r.addInterceptor(this).addPathPatterns("/api/**").excludePathPatterns("/api/publico/**", "/api/console/**");
    }

    @Override
    public boolean preHandle(HttpServletRequest req, HttpServletResponse res, Object handler) throws Exception {
        Modulo m = Modulo.daRota(req.getRequestURI());
        if (m == null) return true;
        Authentication a = SecurityContextHolder.getContext().getAuthentication();
        if (a == null || !(a.getPrincipal() instanceof UsuarioLogado u)) return true; // sem login: a segurança já responde
        if (planos.liberado(u.empresaId()).tem(m)) return true;
        res.setStatus(403);
        res.setContentType("application/json;charset=UTF-8");
        res.getWriter().write("{\"erro\":\"O plano da sua empresa não inclui " + m.nome() + ". Fale com a Vantia Tech para liberar.\"}");
        return false;
    }
}
