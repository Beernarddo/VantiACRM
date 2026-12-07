package tech.vantia.crm.auth;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import tech.vantia.crm.auditoria.AuditoriaService;
import tech.vantia.crm.comum.Cofre;
import tech.vantia.crm.comum.EmailService;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.empresa.Empresa;
import tech.vantia.crm.empresa.EmpresaRepository;
import tech.vantia.crm.empresa.EmpresaService;
import tech.vantia.crm.empresa.Segmento;
import tech.vantia.crm.funil.FunilService;
import tech.vantia.crm.perda.MotivoPerdaService;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;

/**
 * Cadastro de conta, login (com verificação em duas etapas) e "esqueci minha senha". São as
 * operações que rodam como SISTEMA (enxergando todas as empresas), porque ainda não se sabe de
 * qual empresa a pessoa é.
 */
@Service
public class AuthService {

    /**
     * token: sessão pronta. desafio: quando a pessoa tem verificação em duas etapas, o login devolve
     * só o desafio, e o token sai em /entrar/2fa com o código do app.
     */
    public record Sessao(String token, boolean trocarSenha, String desafio) {
        public Sessao(String token, boolean trocarSenha) { this(token, trocarSenha, null); }
    }

    /** Conta criada pela Vantia para um cliente: o admin entra com a senha provisória. */
    public record ContaCriada(Long empresaId, Long usuarioId, String email, String senhaProvisoria) { }

    private static final String MSG_BLOQUEADA = "Acesso desativado. Fale com o administrador da sua empresa.";

    private final UsuarioRepository usuarios;
    private final EmpresaRepository empresas;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final LimiteDeTentativas limite;
    private final TransactionTemplate tx;
    private final FunilService funil;
    private final MotivoPerdaService motivosPerda;
    private final DoisFatoresService doisFatores;
    private final AuditoriaService auditoria;
    private final EmailService email;
    private final JdbcTemplate jdbc;
    private final String urlPublica;
    @org.springframework.beans.factory.annotation.Value("${vantia.plano-cadastro:Completo}")
    private String planoCadastro;

    /** Quem se cadastra pelo site entra em teste grátis por tantos dias (0 = sem teste). */
    @org.springframework.beans.factory.annotation.Value("${vantia.teste.dias-cadastro:14}")
    private int diasTesteCadastro;
    /** Hash de mentira: o login com e-mail inexistente demora o mesmo que com senha errada. */
    private final String hashFalso;

    public AuthService(UsuarioRepository usuarios, EmpresaRepository empresas, PasswordEncoder encoder,
                       JwtService jwt, LimiteDeTentativas limite, TransactionTemplate tx, FunilService funil,
                       MotivoPerdaService motivosPerda, DoisFatoresService doisFatores, AuditoriaService auditoria,
                       EmailService email, JdbcTemplate jdbc, @Value("${vantia.url-publica}") String urlPublica) {
        this.usuarios = usuarios;
        this.empresas = empresas;
        this.encoder = encoder;
        this.jwt = jwt;
        this.limite = limite;
        this.tx = tx;
        this.funil = funil;
        this.motivosPerda = motivosPerda;
        this.doisFatores = doisFatores;
        this.auditoria = auditoria;
        this.email = email;
        this.jdbc = jdbc;
        this.urlPublica = urlPublica.replaceAll("/+$", "");
        this.hashFalso = encoder.encode("senha-que-ninguem-usa");
    }

    // ---------- cadastro ----------

    public Sessao cadastrar(String nomeEmpresa, String nome, String email, String senha) {
        return cadastrar(nomeEmpresa, nome, email, senha, null);
    }

    /** segmento = modelo de partida (Segmento); vazio = Assinatura, o desenho original. */
    public Sessao cadastrar(String nomeEmpresa, String nome, String email, String senha, String segmento) {
        SenhaPolitica.validar(senha);
        Usuario admin = criarEmpresaComAdmin(nomeEmpresa, nome, email, encoder.encode(senha), false, segmento);
        // Conta criada pelo site entra no plano de cadastro (padrão: Completo) em teste grátis.
        jdbc.update("update empresas set plano_id = (select id from planos where nome = ?) where id = ?", planoCadastro, admin.getEmpresaId());
        if (diasTesteCadastro > 0) {
            java.time.LocalDate ate = java.time.LocalDate.now().plusDays(diasTesteCadastro);
            jdbc.update("update empresas set teste_ate = ? where id = ?", java.sql.Date.valueOf(ate), admin.getEmpresaId());
            auditoria.registrar(admin.getEmpresaId(), admin.getId(), admin.getNome(), "CONTA_CRIADA",
                    "Cadastro pelo site, em teste grátis até " + ate.format(java.time.format.DateTimeFormatter.ofPattern("dd/MM/yyyy")));
        } else {
            jdbc.update("update empresas set pago_desde = ? where id = ?", java.sql.Date.valueOf(java.time.LocalDate.now()), admin.getEmpresaId());
            auditoria.registrar(admin.getEmpresaId(), admin.getId(), admin.getNome(), "CONTA_CRIADA", "Cadastro pelo site");
        }
        return new Sessao(jwt.gerar(admin.getId(), admin.getEmpresaId()), false);
    }

    /** A Vantia cria a conta do cliente (área Vantia Tech): admin com senha provisória. */
    public ContaCriada criarContaCliente(String nomeEmpresa, String nome, String email, String segmento, Long planoId) {
        String provisoria = SenhaPolitica.provisoria();
        Usuario admin = criarEmpresaComAdmin(nomeEmpresa, nome, email, encoder.encode(provisoria), true, segmento);
        jdbc.update("update empresas set plano_id = ? where id = ?", planoId, admin.getEmpresaId());
        return new ContaCriada(admin.getEmpresaId(), admin.getId(), admin.getEmail(), provisoria);
    }

    private Usuario criarEmpresaComAdmin(String nomeEmpresa, String nome, String email, String hash, boolean provisoria, String segmento) {
        Segmento seg = Segmento.de(segmento);
        if (seg == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Tipo de negócio inválido.");
        String emailNorm = Usuario.normalizarEmail(email);
        return TenantContext.comoSistema(() -> tx.execute(s -> {
            if (usuarios.findByEmail(emailNorm).isPresent()) {
                throw new NegocioException(HttpStatus.CONFLICT, "Este e-mail já tem uma conta. Entre com ele.");
            }
            Empresa nova = new Empresa(nomeEmpresa.trim());
            EmpresaService.aplicar(nova, seg);
            Empresa empresa = empresas.save(nova);
            Usuario admin = new Usuario(nome.trim(), emailNorm, hash, Papel.ADMIN);
            admin.setEmpresaId(empresa.getId());
            admin.setTrocarSenha(provisoria);
            if (!provisoria) admin.setUltimoAcesso(LocalDateTime.now());
            usuarios.saveAndFlush(admin);
            funil.criarPadrao(empresa.getId(), seg.etapas().stream()
                    .map(e -> new FunilService.EtapaReq(null, e.nome(), e.probabilidade())).toList());
            motivosPerda.criarPadrao(empresa.getId(), seg.motivosPerda());
            return admin;
        }));
    }

    // ---------- login ----------

    public Sessao entrar(String email, String senha) {
        String emailNorm = Usuario.normalizarEmail(email);
        if (limite.bloqueado(emailNorm)) {
            throw new NegocioException(HttpStatus.TOO_MANY_REQUESTS,
                    "Muitas tentativas. Espere 15 minutos e tente de novo.");
        }
        Object[] r = TenantContext.comoSistema(() -> tx.execute(s -> {
            Usuario u = usuarios.findByEmail(emailNorm).orElse(null);
            boolean senhaOk = encoder.matches(senha, u != null ? u.getSenhaHash() : hashFalso);
            if (u == null) return null;
            if (!senhaOk) return new Object[]{u.getEmpresaId(), u.getId(), u.getNome()};
            exigirAtivo(u);
            if (u.isTotpAtivo()) return new Object[]{new Sessao(null, false, jwt.gerarDesafio(u.getId()))};
            u.setUltimoAcesso(LocalDateTime.now());
            return new Object[]{new Sessao(jwt.gerar(u.getId(), u.getEmpresaId()), u.isTrocarSenha()), u.getEmpresaId(), u.getId(), u.getNome()};
        }));
        if (r == null || !(r[0] instanceof Sessao sessao)) {
            limite.registrarFalha(emailNorm);
            if (r != null) auditoria.registrar((Long) r[0], (Long) r[1], (String) r[2], "LOGIN_FALHOU", null);
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "E-mail ou senha incorretos.");
        }
        limite.limparFalhas(emailNorm);
        if (sessao.token() != null) auditoria.registrar((Long) r[1], (Long) r[2], (String) r[3], "LOGIN", null);
        return sessao;
    }

    /** Segundo passo: o código do app autenticador (ou um código de recuperação). */
    public Sessao entrarComCodigo(String desafio, String codigo) {
        long usuarioId;
        try {
            usuarioId = jwt.lerDesafio(desafio);
        } catch (Exception e) {
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "O tempo para digitar o código acabou. Entre de novo.");
        }
        String chave = "2fa:" + usuarioId;
        if (limite.bloqueado(chave)) {
            throw new NegocioException(HttpStatus.TOO_MANY_REQUESTS, "Muitas tentativas. Espere 15 minutos e tente de novo.");
        }
        Object[] r = TenantContext.comoSistema(() -> tx.execute(s -> {
            Usuario u = usuarios.findById(usuarioId).orElse(null);
            if (u == null) return null;
            exigirAtivo(u);
            if (!doisFatores.confere(u, codigo)) return new Object[]{false, u.getEmpresaId(), u.getId(), u.getNome()};
            u.setUltimoAcesso(LocalDateTime.now());
            return new Object[]{new Sessao(jwt.gerar(u.getId(), u.getEmpresaId()), u.isTrocarSenha()), u.getEmpresaId(), u.getId(), u.getNome()};
        }));
        if (r == null) throw new NegocioException(HttpStatus.UNAUTHORIZED, "Entre de novo.");
        if (!(r[0] instanceof Sessao sessao)) {
            limite.registrarFalha(chave);
            auditoria.registrar((Long) r[1], (Long) r[2], (String) r[3], "LOGIN_2FA_FALHOU", null);
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "Código não confere.");
        }
        limite.limparFalhas(chave);
        auditoria.registrar((Long) r[1], (Long) r[2], (String) r[3], "LOGIN", "Com verificação em duas etapas");
        return sessao;
    }

    private void exigirAtivo(Usuario u) {
        Empresa e = empresas.findById(u.getEmpresaId()).orElse(null);
        if (e == null || !e.isAtiva()) {
            throw new NegocioException(HttpStatus.FORBIDDEN, e != null && e.getBloqueioMotivo() != null
                    ? "Conta suspensa: " + e.getBloqueioMotivo() + ". Fale com a Vantia Tech." : MSG_BLOQUEADA);
        }
        if (!u.isAtivo()) throw new NegocioException(HttpStatus.FORBIDDEN, MSG_BLOQUEADA);
    }

    // ---------- esqueci minha senha ----------

    /** Sempre responde igual (não revela se o e-mail existe). O link vale 1 hora e uma vez. */
    public void esqueciSenha(String emailInformado) {
        String emailNorm = Usuario.normalizarEmail(emailInformado);
        if (emailNorm == null || emailNorm.isBlank()) return;
        String chave = "esqueci:" + emailNorm;
        if (limite.bloqueado(chave)) return;
        limite.registrarFalha(chave); // no máximo 5 links a cada 15 minutos por e-mail
        Usuario u = TenantContext.comoSistema(() -> tx.execute(s -> usuarios.findByEmail(emailNorm)
                .filter(Usuario::isAtivo)
                .filter(x -> empresas.findById(x.getEmpresaId()).map(Empresa::isAtiva).orElse(false))
                .orElse(null)));
        if (u == null) return;
        String token = Cofre.aleatorio(32);
        jdbc.update("update senha_tokens set usado_em = ? where usuario_id = ? and usado_em is null",
                Timestamp.valueOf(LocalDateTime.now()), u.getId());
        jdbc.update("insert into senha_tokens (usuario_id, hash, expira_em, criado_em) values (?,?,?,?)",
                u.getId(), Cofre.sha256Hex(token), Timestamp.valueOf(LocalDateTime.now().plusHours(1)),
                Timestamp.valueOf(LocalDateTime.now()));
        String link = urlPublica + "/#/redefinir/" + token;
        email.enviar(new EmailService.Email(u.getEmail(), "Vantia CRM: crie uma nova senha",
                "Olá, " + u.getNome().split(" ")[0] + ".\n\nRecebemos um pedido para trocar a senha da sua conta no Vantia CRM.\n"
                        + "Para criar uma nova senha, abra o link abaixo (vale por 1 hora):\n\n" + link
                        + "\n\nSe não foi você, ignore este e-mail: sua senha continua a mesma.", null, "Vantia CRM"));
        auditoria.registrar(u.getEmpresaId(), u.getId(), u.getNome(), "SENHA_ESQUECIDA", null);
    }

    public void redefinirSenha(String token, String nova) {
        SenhaPolitica.validar(nova);
        String hash = Cofre.sha256Hex(token == null ? "" : token);
        List<Long> ids = jdbc.queryForList("select usuario_id from senha_tokens where hash = ? and usado_em is null and expira_em > ?",
                Long.class, hash, Timestamp.valueOf(LocalDateTime.now()));
        if (ids.isEmpty()) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Este link já foi usado ou venceu. Peça um novo em \"Esqueci minha senha\".");
        }
        Long usuarioId = ids.get(0);
        Object[] r = TenantContext.comoSistema(() -> tx.execute(s -> {
            Usuario u = usuarios.findById(usuarioId).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
            exigirAtivo(u);
            u.setSenhaHash(encoder.encode(nova));
            u.setTrocarSenha(false);
            return new Object[]{u.getEmpresaId(), u.getId(), u.getNome(), u.getEmail()};
        }));
        jdbc.update("update senha_tokens set usado_em = ? where usuario_id = ? and usado_em is null",
                Timestamp.valueOf(LocalDateTime.now()), usuarioId);
        limite.limparFalhas((String) r[3]);
        auditoria.registrar((Long) r[0], (Long) r[1], (String) r[2], "SENHA_REDEFINIDA", null);
    }

    // ---------- suporte da Vantia ----------

    /** Token de 1 hora como o administrador mais antigo da empresa, marcado como suporte. */
    public Sessao entrarComoSuporte(Long empresaId, Long operadorId, String operadorNome) {
        Usuario admin = TenantContext.comoSistema(() -> tx.execute(s -> {
            if (empresas.findById(empresaId).isEmpty()) throw NegocioException.naoEncontrado("Conta");
            return usuarios.findAll().stream()
                    .filter(u -> u.getEmpresaId().equals(empresaId) && u.isAtivo() && u.getPapel() == Papel.ADMIN)
                    .min(java.util.Comparator.comparing(Usuario::getId))
                    .orElseThrow(() -> new NegocioException(HttpStatus.CONFLICT, "Esta conta não tem administrador ativo."));
        }));
        auditoria.registrar(empresaId, null, operadorNome + " (Vantia Tech)", "VANTIA_ACESSO",
                "Entrou como " + admin.getNome() + " para suporte");
        return new Sessao(jwt.gerarSuporte(admin.getId(), empresaId, operadorId, operadorNome), false);
    }
}
