package tech.vantia.crm.auth;

import io.jsonwebtoken.Claims;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;
import tech.vantia.crm.empresa.EmpresaRepository;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.io.IOException;
import java.util.List;
import java.util.Optional;
import java.util.Set;

/**
 * Lê o token, define a empresa da requisição e confere no banco que o usuário e a empresa
 * continuam ativos (desativar alguém corta o acesso na hora, sem esperar o token vencer).
 */
public class JwtFilter extends OncePerRequestFilter {

    /** Com senha provisória, só estas rotas funcionam até a pessoa trocar a senha. */
    private static final Set<String> LIBERADO_COM_SENHA_PROVISORIA = Set.of("/api/eu", "/api/eu/senha");

    private final JwtService jwt;
    private final UsuarioRepository usuarios;
    private final EmpresaRepository empresas;

    public JwtFilter(JwtService jwt, UsuarioRepository usuarios, EmpresaRepository empresas) {
        this.jwt = jwt;
        this.usuarios = usuarios;
        this.empresas = empresas;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        try {
            String header = req.getHeader("Authorization");
            if (header != null && header.startsWith("Bearer ")) {
                if (!autenticar(header.substring(7), req, res)) return;
            }
            chain.doFilter(req, res);
        } finally {
            TenantContext.limpar();
            SecurityContextHolder.clearContext();
        }
    }

    private boolean autenticar(String token, HttpServletRequest req, HttpServletResponse res) throws IOException {
        long usuarioId;
        long empresaId;
        try {
            Claims c = jwt.ler(token);
            usuarioId = Long.parseLong(c.getSubject());
            empresaId = ((Number) c.get("emp")).longValue();
        } catch (Exception e) {
            return negar(res, 401, "Sessão expirada. Entre de novo.");
        }
        if (empresaId <= 0) return negar(res, 401, "Sessão inválida.");

        TenantContext.definir(empresaId);
        Optional<Usuario> u = usuarios.buscar(usuarioId);
        boolean empresaAtiva = empresas.findById(empresaId).map(e -> e.isAtiva()).orElse(false);
        if (u.isEmpty() || !u.get().isAtivo() || !empresaAtiva) {
            return negar(res, 401, "Acesso desativado. Fale com o administrador da sua empresa.");
        }
        Usuario usuario = u.get();
        if (usuario.isTrocarSenha() && !LIBERADO_COM_SENHA_PROVISORIA.contains(req.getRequestURI())) {
            return negar(res, 403, "Troque a senha provisória para continuar.");
        }

        UsuarioLogado logado = new UsuarioLogado(usuario.getId(), empresaId, usuario.getPapel(),
                usuario.getNome(), usuario.getEmail());
        var auth = new UsernamePasswordAuthenticationToken(logado, null,
                List.of(new SimpleGrantedAuthority("ROLE_" + usuario.getPapel().name())));
        SecurityContextHolder.getContext().setAuthentication(auth);
        return true;
    }

    private static boolean negar(HttpServletResponse res, int status, String msg) throws IOException {
        res.setStatus(status);
        res.setContentType("application/json;charset=UTF-8");
        res.getWriter().write("{\"erro\":\"" + msg.replace("\"", "'") + "\"}");
        return false;
    }
}
