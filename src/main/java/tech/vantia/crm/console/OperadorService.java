package tech.vantia.crm.console;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import tech.vantia.crm.auth.JwtService;
import tech.vantia.crm.auth.LimiteDeTentativas;
import tech.vantia.crm.auth.SenhaPolitica;
import tech.vantia.crm.auth.Totp;
import tech.vantia.crm.comum.Cofre;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.QrCode;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.*;

/**
 * Equipe da Vantia no Console: login próprio (fora das empresas clientes) e verificação em duas
 * etapas obrigatória: no primeiro acesso a pessoa já configura o app autenticador.
 */
@Service
public class OperadorService {

    private static final Logger LOG = LoggerFactory.getLogger(OperadorService.class);

    /** token = sessão pronta; desafio = pedir o código; configurar = primeiro acesso, mostrar o QR. */
    public record Entrada(String token, String desafio, String configurar, String segredo, String qrSvg, boolean trocarSenha) { }

    public record OperadorDto(Long id, String nome, String email, boolean ativo, boolean doisFatores, LocalDateTime ultimoAcesso,
                              boolean trocarSenha) { }

    public record Criado(OperadorDto operador, String senhaProvisoria) { }

    private final JdbcTemplate jdbc;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final Cofre cofre;
    private final LimiteDeTentativas limite;
    private final List<String> iniciais;
    private final String senhaInicial;
    private final String hashFalso;
    private final boolean exigir2fa;

    public OperadorService(JdbcTemplate jdbc, PasswordEncoder encoder, JwtService jwt, Cofre cofre, LimiteDeTentativas limite,
                           @Value("${vantia.plataforma.admins:}") String iniciais,
                           @Value("${vantia.console.senha-inicial:}") String senhaInicial,
                           @Value("${vantia.console.exigir-2fa:true}") boolean exigir2fa) {
        this.exigir2fa = exigir2fa;
        this.jdbc = jdbc;
        this.encoder = encoder;
        this.jwt = jwt;
        this.cofre = cofre;
        this.limite = limite;
        this.iniciais = Arrays.stream(iniciais.split(",")).map(s -> s.trim().toLowerCase()).filter(s -> !s.isEmpty()).toList();
        this.senhaInicial = senhaInicial;
        this.hashFalso = encoder.encode("senha-que-ninguem-usa");
    }

    /**
     * Primeiro acesso ao Console: cada e-mail de VANTIA_PLATAFORMA_ADMINS vira operador (só se ainda não
     * existir). A senha é a mesma do login dele no CRM, se tiver; senão VANTIA_CONSOLE_SENHA_INICIAL;
     * senão uma provisória escrita no log uma única vez.
     */
    @EventListener(ApplicationReadyEvent.class)
    public void criarIniciais() {
        for (String email : iniciais) {
            Integer n = jdbc.queryForObject("select count(*) from operadores where lower(email) = ?", Integer.class, email);
            if (n != null && n > 0) continue;
            List<Map<String, Object>> u = jdbc.queryForList("select nome, senha_hash from usuarios where lower(email) = ?", email);
            String nome = u.isEmpty() ? email.split("@")[0] : (String) u.get(0).get("nome");
            String hash;
            boolean trocar = false;
            if (!u.isEmpty()) hash = (String) u.get(0).get("senha_hash");
            else if (!senhaInicial.isBlank()) hash = encoder.encode(senhaInicial);
            else {
                String p = SenhaPolitica.provisoria();
                hash = encoder.encode(p);
                trocar = true;
                LOG.warn("Console Vantia: operador {} criado com a senha provisória {} (troque no primeiro acesso).", email, p);
            }
            jdbc.update("insert into operadores (nome, email, senha_hash, trocar_senha, criado_em) values (?,?,?,?,?)",
                    nome, email, hash, trocar, Timestamp.valueOf(LocalDateTime.now()));
        }
    }

    // ---------- login ----------

    public Entrada entrar(String email, String senha) {
        String e = email == null ? "" : email.trim().toLowerCase();
        String chave = "op:" + e;
        if (limite.bloqueado(chave)) throw new NegocioException(HttpStatus.TOO_MANY_REQUESTS, "Muitas tentativas. Espere 15 minutos.");
        List<Map<String, Object>> l = jdbc.queryForList("select * from operadores where lower(email) = ?", e);
        Map<String, Object> o = l.isEmpty() ? null : l.get(0);
        boolean ok = encoder.matches(senha == null ? "" : senha, o == null ? hashFalso : (String) o.get("senha_hash"));
        if (o == null || !ok || !Boolean.TRUE.equals(o.get("ativo"))) {
            limite.registrarFalha(chave);
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "E-mail ou senha incorretos.");
        }
        limite.limparFalhas(chave);
        long id = ((Number) o.get("id")).longValue();
        boolean trocar = Boolean.TRUE.equals(o.get("trocar_senha"));
        if (!exigir2fa) {
            // Desligado por configuração (vantia.console.exigir-2fa=false): entra só com a senha.
            jdbc.update("update operadores set ultimo_acesso = ? where id = ?", Timestamp.valueOf(LocalDateTime.now()), id);
            return new Entrada(jwt.gerarOperador(id), null, null, null, null, trocar);
        }
        if (!Boolean.TRUE.equals(o.get("totp_ativo"))) {
            // Primeiro acesso: gera o segredo e só libera depois de confirmar um código.
            String segredo = Totp.novoSegredo();
            jdbc.update("update operadores set totp_segredo = ? where id = ?", cofre.cifrar(segredo), id);
            return new Entrada(null, null, jwt.gerarEtapaOperador(id, "op-configurar"), segredo,
                    QrCode.svg(Totp.uri(segredo, e, "Vantia Console")), trocar);
        }
        return new Entrada(null, jwt.gerarEtapaOperador(id, "op-2fa"), null, null, null, trocar);
    }

    public Entrada confirmarCodigo(String desafio, String codigo, boolean configurando) {
        long id;
        try {
            id = jwt.lerEtapaOperador(desafio, configurando ? "op-configurar" : "op-2fa");
        } catch (Exception e) {
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "O tempo acabou. Entre de novo.");
        }
        String chave = "op2fa:" + id;
        if (limite.bloqueado(chave)) throw new NegocioException(HttpStatus.TOO_MANY_REQUESTS, "Muitas tentativas. Espere 15 minutos.");
        Map<String, Object> o = jdbc.queryForMap("select * from operadores where id = ?", id);
        if (!Boolean.TRUE.equals(o.get("ativo"))) throw new NegocioException(HttpStatus.UNAUTHORIZED, "Acesso desativado.");
        String segredo = cofre.decifrar((String) o.get("totp_segredo"));
        if (!Totp.confere(segredo, codigo)) {
            limite.registrarFalha(chave);
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "Código não confere.");
        }
        limite.limparFalhas(chave);
        if (configurando) jdbc.update("update operadores set totp_ativo = true where id = ?", id);
        jdbc.update("update operadores set ultimo_acesso = ? where id = ?", Timestamp.valueOf(LocalDateTime.now()), id);
        return new Entrada(jwt.gerarOperador(id), null, null, null, null, Boolean.TRUE.equals(o.get("trocar_senha")));
    }

    /** Usado pelo filtro de segurança: operador ativo ou null. */
    public OperadorLogado carregar(long id) {
        List<OperadorLogado> l = jdbc.query("select id, nome, email from operadores where id = ? and ativo = true",
                (rs, i) -> new OperadorLogado(rs.getLong(1), rs.getString(2), rs.getString(3)), id);
        return l.isEmpty() ? null : l.get(0);
    }

    // ---------- equipe Vantia ----------

    public OperadorDto eu() {
        return listar().stream().filter(o -> o.id().equals(OperadorLogado.atual().id())).findFirst().orElseThrow();
    }

    public List<OperadorDto> listar() {
        return jdbc.query("select * from operadores order by ativo desc, lower(nome)", (rs, i) -> new OperadorDto(rs.getLong("id"),
                rs.getString("nome"), rs.getString("email"), rs.getBoolean("ativo"), rs.getBoolean("totp_ativo"),
                rs.getTimestamp("ultimo_acesso") == null ? null : rs.getTimestamp("ultimo_acesso").toLocalDateTime(), rs.getBoolean("trocar_senha")));
    }

    public Criado criar(String nome, String email) {
        if (nome == null || nome.isBlank() || email == null || !email.contains("@")) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Informe nome e e-mail.");
        }
        String p = SenhaPolitica.provisoria();
        try {
            jdbc.update("insert into operadores (nome, email, senha_hash, trocar_senha, criado_em) values (?,?,?,true,?)",
                    nome.trim(), email.trim().toLowerCase(), encoder.encode(p), Timestamp.valueOf(LocalDateTime.now()));
        } catch (org.springframework.dao.DataIntegrityViolationException e) {
            throw new NegocioException(HttpStatus.CONFLICT, "Este e-mail já está na equipe.");
        }
        return new Criado(listar().stream().filter(o -> o.email().equals(email.trim().toLowerCase())).findFirst().orElseThrow(), p);
    }

    public void ativar(Long id, boolean ativo) {
        if (id.equals(OperadorLogado.atual().id()) && !ativo) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Você não pode desativar o próprio acesso.");
        }
        if (jdbc.update("update operadores set ativo = ? where id = ?", ativo, id) == 0) throw NegocioException.naoEncontrado("Operador");
    }

    /** Perdeu o celular: no próximo login configura o app de novo. */
    public void zerar2fa(Long id) {
        if (jdbc.update("update operadores set totp_ativo = false, totp_segredo = null where id = ?", id) == 0) {
            throw NegocioException.naoEncontrado("Operador");
        }
    }

    public void trocarSenha(String atual, String nova) {
        Long id = OperadorLogado.atual().id();
        String hash = jdbc.queryForObject("select senha_hash from operadores where id = ?", String.class, id);
        if (!encoder.matches(atual == null ? "" : atual, hash)) throw new NegocioException(HttpStatus.BAD_REQUEST, "A senha atual não confere.");
        SenhaPolitica.validar(nova);
        jdbc.update("update operadores set senha_hash = ?, trocar_senha = false where id = ?", encoder.encode(nova), id);
    }
}
