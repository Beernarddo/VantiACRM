package tech.vantia.crm.auditoria;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.Pagina;

import java.sql.Timestamp;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Registro de quem fez o quê. Grava por JDBC (fora do filtro de empresa do Hibernate) porque
 * também registra eventos sem login completo (senha errada, esqueci a senha) e ações da Vantia.
 * Falha ao registrar nunca derruba a ação principal.
 */
@Service
public class AuditoriaService {

    /** Ações registradas, com o nome para a tela. */
    public static final Map<String, String> ACOES = new java.util.LinkedHashMap<>();
    static {
        ACOES.put("LOGIN", "Entrou");
        ACOES.put("LOGIN_FALHOU", "Senha errada");
        ACOES.put("LOGIN_2FA_FALHOU", "Código de verificação errado");
        ACOES.put("SENHA_TROCADA", "Trocou a senha");
        ACOES.put("SENHA_ESQUECIDA", "Pediu link de nova senha");
        ACOES.put("SENHA_REDEFINIDA", "Redefiniu a senha pelo link");
        ACOES.put("2FA_ATIVADA", "Ativou a verificação em duas etapas");
        ACOES.put("2FA_DESATIVADA", "Desativou a verificação em duas etapas");
        ACOES.put("USUARIO_CRIADO", "Criou usuário");
        ACOES.put("USUARIO_ALTERADO", "Alterou usuário");
        ACOES.put("USUARIO_SENHA", "Gerou senha provisória");
        ACOES.put("EXCLUSAO", "Excluiu registro");
        ACOES.put("CONFIGURACAO", "Mudou configuração");
        ACOES.put("CHAVE_API", "Chave de API");
        ACOES.put("CANAL", "Canal de mensagens");
        ACOES.put("LOJA", "Loja virtual");
        ACOES.put("VANTIA_ACESSO", "Suporte da Vantia entrou na conta");
        ACOES.put("VANTIA_CONTA", "Vantia alterou a conta");
        ACOES.put("VANTIA_TESTE", "Teste grátis");
        ACOES.put("VANTIA_TESTE_FIM", "Teste grátis acabou");
        ACOES.put("VANTIA_CONVERSAO", "Virou cliente pagante");
        ACOES.put("CONTA_CRIADA", "Conta criada");
    }

    public record Registro(Long id, String acao, String acaoNome, Long usuarioId, String usuarioNome, String detalhe,
                           String ip, LocalDateTime em) { }

    private final JdbcTemplate jdbc;

    private static AuditoriaService instancia;

    public AuditoriaService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
        instancia = this;
    }

    /** Atalho para os serviços de negócio (exclusões, configurações) sem injetar o serviço. */
    public static void anotar(String acao, String detalhe) {
        if (instancia != null) instancia.registrar(acao, detalhe);
    }

    /** Ação do usuário logado, na empresa dele. */
    public void registrar(String acao, String detalhe) {
        UsuarioLogado u = logado();
        if (u == null) return;
        String nome = u.nome() + (u.suporteVantia() != null ? " (suporte Vantia: " + u.suporteVantia() + ")" : "");
        registrar(u.empresaId(), u.id(), nome, acao, detalhe);
    }

    /** Ação com empresa e pessoa explícitas (login, ações da Vantia). */
    public void registrar(Long empresaId, Long usuarioId, String usuarioNome, String acao, String detalhe) {
        if (empresaId == null || empresaId <= 0) return;
        try {
            jdbc.update("insert into auditoria (empresa_id, usuario_id, usuario_nome, acao, detalhe, ip, em) values (?,?,?,?,?,?,?)",
                    empresaId, usuarioId, corta(usuarioNome, 160), acao, corta(detalhe, 500), corta(ip(), 60),
                    Timestamp.valueOf(LocalDateTime.now()));
        } catch (Exception ignorado) {
            // A auditoria não pode impedir o login ou a ação.
        }
    }

    /** Lista da empresa logada (só administrador chega aqui). */
    public Pagina<Registro> listar(String acao, Long usuarioId, LocalDate de, LocalDate ate, Integer pagina) {
        long empresa = UsuarioLogado.atual().empresaId();
        StringBuilder where = new StringBuilder(" where empresa_id = ?");
        List<Object> args = new ArrayList<>(List.of(empresa));
        if (acao != null && !acao.isBlank()) { where.append(" and acao = ?"); args.add(acao); }
        if (usuarioId != null) { where.append(" and usuario_id = ?"); args.add(usuarioId); }
        if (de != null) { where.append(" and em >= ?"); args.add(Timestamp.valueOf(de.atStartOfDay())); }
        if (ate != null) { where.append(" and em < ?"); args.add(Timestamp.valueOf(ate.plusDays(1).atStartOfDay())); }
        int tamanho = 50;
        int p = pagina == null || pagina < 0 ? 0 : pagina;
        Long total = jdbc.queryForObject("select count(*) from auditoria" + where, Long.class, args.toArray());
        List<Object> argsPagina = new ArrayList<>(args);
        argsPagina.add(tamanho);
        argsPagina.add(p * tamanho);
        List<Registro> itens = jdbc.query("select * from auditoria" + where + " order by em desc, id desc limit ? offset ?",
                (rs, i) -> new Registro(rs.getLong("id"), rs.getString("acao"), ACOES.getOrDefault(rs.getString("acao"), rs.getString("acao")),
                        (Long) rs.getObject("usuario_id"), rs.getString("usuario_nome"), rs.getString("detalhe"), rs.getString("ip"),
                        rs.getTimestamp("em").toLocalDateTime()),
                argsPagina.toArray());
        long t = total == null ? 0 : total;
        return new Pagina<>(itens, p, (int) ((t + tamanho - 1) / tamanho), t);
    }

    private static UsuarioLogado logado() {
        Authentication a = SecurityContextHolder.getContext().getAuthentication();
        return a != null && a.getPrincipal() instanceof UsuarioLogado u ? u : null;
    }

    private static String ip() {
        if (!(RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes s)) return null;
        HttpServletRequest r = s.getRequest();
        String f = r.getHeader("X-Forwarded-For");
        return f != null && !f.isBlank() ? f.split(",")[0].trim() : r.getRemoteAddr();
    }

    private static String corta(String s, int max) {
        return s == null ? null : (s.length() > max ? s.substring(0, max) : s);
    }
}
