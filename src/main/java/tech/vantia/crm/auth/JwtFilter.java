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
import tech.vantia.crm.integracao.ChaveApi;
import tech.vantia.crm.integracao.ChaveApiRepository;
import tech.vantia.crm.integracao.ChaveApiService;
import tech.vantia.crm.usuario.Papel;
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

    public static final String ROTA_INTEGRACAO = "/api/integracao/";

    private final JwtService jwt;
    private final UsuarioRepository usuarios;
    private final EmpresaRepository empresas;
    private final ChaveApiRepository chaves;
    private final ChaveApiService chaveService;

    private final tech.vantia.crm.console.OperadorService operadores;
    private final RegistroDeUso uso;

    public JwtFilter(JwtService jwt, UsuarioRepository usuarios, EmpresaRepository empresas,
                     ChaveApiRepository chaves, ChaveApiService chaveService, tech.vantia.crm.console.OperadorService operadores,
                     RegistroDeUso uso) {
        this.operadores = operadores;
        this.uso = uso;
        this.jwt = jwt;
        this.usuarios = usuarios;
        this.empresas = empresas;
        this.chaves = chaves;
        this.chaveService = chaveService;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
            throws ServletException, IOException {
        try {
            String header = req.getHeader("Authorization");
            String token = header != null && header.startsWith("Bearer ") ? header.substring(7).trim() : null;
            if (token == null) token = req.getHeader("X-Api-Key");
            boolean rotaIntegracao = req.getRequestURI().startsWith(ROTA_INTEGRACAO);

            if (token != null) {
                boolean ehChave = token.startsWith(ChaveApiService.PREFIXO);
                // Chave de API só abre a API de integração; login de pessoa não abre a integração.
                if (ehChave != rotaIntegracao) {
                    negar(res, 401, ehChave ? "Chave de API só vale para /api/integracao."
                            : "Use uma chave de API (Configurações > Integrações).");
                    return;
                }
                boolean ok = ehChave ? autenticarChave(token, res) : autenticar(token, req, res);
                if (!ok) return;
            }
            chain.doFilter(req, res);
        } finally {
            TenantContext.limpar();
            SecurityContextHolder.clearContext();
        }
    }

    private boolean autenticarChave(String segredo, HttpServletResponse res) throws IOException {
        Optional<ChaveApi> achada = TenantContext.comoSistema(() -> chaves.porHash(ChaveApiService.hash(segredo)));
        if (achada.isEmpty() || achada.get().isRevogada()) return negar(res, 401, "Chave de API inválida ou revogada.");
        ChaveApi chave = achada.get();
        Usuario dono = chave.getCriadoPor();
        long empresaId = chave.getEmpresaId();
        boolean empresaAtiva = empresas.findById(empresaId).map(e -> e.isAtiva()).orElse(false);
        if (!empresaAtiva || !dono.isAtivo() || dono.getPapel() != Papel.ADMIN) {
            return negar(res, 401, "Chave de API sem efeito: quem a criou não é mais administrador ativo.");
        }
        TenantContext.definir(empresaId);
        chaveService.registrarUso(chave.getId());
        UsuarioLogado logado = new UsuarioLogado(dono.getId(), empresaId, Papel.ADMIN,
                "Integração " + chave.getNome(), dono.getEmail());
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(
                logado, null, List.of(new SimpleGrantedAuthority("ROLE_INTEGRACAO"))));
        return true;
    }

    private boolean autenticar(String token, HttpServletRequest req, HttpServletResponse res) throws IOException {
        long usuarioId;
        long empresaId;
        String suporte;
        boolean rotaConsole = req.getRequestURI().startsWith("/api/console/");
        try {
            Claims c = jwt.ler(token);
            // O desafio da verificação em duas etapas não é sessão.
            if (c.get("etapa") != null) return negar(res, 401, "Sessão inválida.");
            // Console Vantia: login da equipe Vantia só abre /api/console; login de cliente não abre o console.
            if (c.get("op") != null) {
                if (!rotaConsole) return negar(res, 401, "Login do Console não vale no CRM.");
                var op = operadores.carregar(Long.parseLong(c.getSubject()));
                if (op == null) return negar(res, 401, "Acesso ao Console desativado.");
                SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(op, null,
                        List.of(new SimpleGrantedAuthority("ROLE_CONSOLE"))));
                return true;
            }
            if (rotaConsole) return negar(res, 401, "Entre no Console Vantia.");
            usuarioId = Long.parseLong(c.getSubject());
            empresaId = ((Number) c.get("emp")).longValue();
            suporte = (String) c.get("supNome");
        } catch (Exception e) {
            return negar(res, 401, "Sessão expirada. Entre de novo.");
        }
        if (empresaId <= 0) return negar(res, 401, "Sessão inválida.");

        TenantContext.definir(empresaId);
        Optional<Usuario> u = usuarios.buscar(usuarioId);
        var empresa = empresas.findById(empresaId).orElse(null);
        // Suporte da Vantia entra mesmo em conta suspensa (para resolver o problema).
        boolean empresaAtiva = empresa != null && (empresa.isAtiva() || suporte != null);
        if (u.isEmpty() || !u.get().isAtivo() || !empresaAtiva) {
            return negar(res, 401, empresa != null && !empresa.isAtiva() && empresa.getBloqueioMotivo() != null
                    ? "Conta suspensa: " + empresa.getBloqueioMotivo() + ". Fale com a Vantia Tech."
                    : "Acesso desativado. Fale com o administrador da sua empresa.");
        }
        Usuario usuario = u.get();
        if (usuario.isTrocarSenha() && suporte == null && !LIBERADO_COM_SENHA_PROVISORIA.contains(req.getRequestURI())) {
            return negar(res, 403, "Troque a senha provisória para continuar.");
        }

        // Gestor com time vê ele + a equipe. Sem ninguém na equipe: sem restrição (como antes dos times).
        List<Long> equipe = null;
        if (usuario.getPapel() == Papel.GESTOR) {
            List<Long> membros = usuarios.idsDaEquipe(usuario.getId());
            if (!membros.isEmpty()) {
                equipe = new java.util.ArrayList<>(membros);
                equipe.add(usuario.getId());
            }
        }
        // Em sessão de suporte, a pessoa da Vantia age como o cliente: sem a área Vantia Tech.
        boolean plataforma = false; // a área da Vantia saiu do CRM (agora é o Console)
        UsuarioLogado logado = new UsuarioLogado(usuario.getId(), empresaId, usuario.getPapel(),
                usuario.getNome(), usuario.getEmail(), equipe, suporte, plataforma);
        List<SimpleGrantedAuthority> papeis = new java.util.ArrayList<>(List.of(new SimpleGrantedAuthority("ROLE_" + usuario.getPapel().name())));
        // Sessão de suporte da Vantia: abre também as configurações que só a Vantia mexe.
        if (suporte != null) papeis.add(new SimpleGrantedAuthority("ROLE_SUPORTE"));
        var auth = new UsernamePasswordAuthenticationToken(logado, null, papeis);
        SecurityContextHolder.getContext().setAuthentication(auth);
        // Sessão de suporte da Vantia não conta como uso do cliente.
        if (suporte == null) uso.marcar(usuario.getId());
        return true;
    }

    private static boolean negar(HttpServletResponse res, int status, String msg) throws IOException {
        res.setStatus(status);
        res.setContentType("application/json;charset=UTF-8");
        res.getWriter().write("{\"erro\":\"" + msg.replace("\"", "'") + "\"}");
        return false;
    }
}
