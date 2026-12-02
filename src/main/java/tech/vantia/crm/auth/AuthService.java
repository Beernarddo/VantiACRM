package tech.vantia.crm.auth;

import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.empresa.Empresa;
import tech.vantia.crm.empresa.EmpresaRepository;
import tech.vantia.crm.empresa.EmpresaService;
import tech.vantia.crm.empresa.Segmento;
import tech.vantia.crm.funil.FunilService;
import tech.vantia.crm.tenant.TenantContext;
import tech.vantia.crm.usuario.Papel;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.time.LocalDateTime;

/**
 * Cadastro de conta e login. São as únicas operações que rodam como SISTEMA (enxergando todas
 * as empresas), porque ainda não se sabe de qual empresa a pessoa é.
 */
@Service
public class AuthService {

    public record Sessao(String token, boolean trocarSenha) { }

    private final UsuarioRepository usuarios;
    private final EmpresaRepository empresas;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final LimiteDeTentativas limite;
    private final TransactionTemplate tx;
    private final FunilService funil;
    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.perda.MotivoPerdaService motivosPerda;
    /** Hash de mentira: o login com e-mail inexistente demora o mesmo que com senha errada. */
    private final String hashFalso;

    public AuthService(UsuarioRepository usuarios, EmpresaRepository empresas, PasswordEncoder encoder,
                       JwtService jwt, LimiteDeTentativas limite, TransactionTemplate tx, FunilService funil) {
        this.funil = funil;
        this.usuarios = usuarios;
        this.empresas = empresas;
        this.encoder = encoder;
        this.jwt = jwt;
        this.limite = limite;
        this.tx = tx;
        this.hashFalso = encoder.encode("senha-que-ninguem-usa");
    }

    public Sessao cadastrar(String nomeEmpresa, String nome, String email, String senha) {
        return cadastrar(nomeEmpresa, nome, email, senha, null);
    }

    /** segmento = modelo de partida (Segmento); vazio = Assinatura, o desenho original. */
    public Sessao cadastrar(String nomeEmpresa, String nome, String email, String senha, String segmento) {
        SenhaPolitica.validar(senha);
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
            Usuario admin = new Usuario(nome.trim(), emailNorm, encoder.encode(senha), Papel.ADMIN);
            admin.setEmpresaId(empresa.getId());
            admin.setUltimoAcesso(LocalDateTime.now());
            usuarios.saveAndFlush(admin);
            funil.criarPadrao(empresa.getId(), seg.etapas().stream()
                    .map(e -> new FunilService.EtapaReq(null, e.nome(), e.probabilidade())).toList());
            motivosPerda.criarPadrao(empresa.getId(), seg.motivosPerda());
            return new Sessao(jwt.gerar(admin.getId(), empresa.getId()), false);
        }));
    }

    public Sessao entrar(String email, String senha) {
        String emailNorm = Usuario.normalizarEmail(email);
        if (limite.bloqueado(emailNorm)) {
            throw new NegocioException(HttpStatus.TOO_MANY_REQUESTS,
                    "Muitas tentativas. Espere 15 minutos e tente de novo.");
        }
        Sessao sessao = TenantContext.comoSistema(() -> tx.execute(s -> {
            Usuario u = usuarios.findByEmail(emailNorm).orElse(null);
            boolean senhaOk = encoder.matches(senha, u != null ? u.getSenhaHash() : hashFalso);
            if (u == null || !senhaOk) return null;
            boolean empresaAtiva = empresas.findById(u.getEmpresaId()).map(Empresa::isAtiva).orElse(false);
            if (!u.isAtivo() || !empresaAtiva) {
                throw new NegocioException(HttpStatus.FORBIDDEN,
                        "Acesso desativado. Fale com o administrador da sua empresa.");
            }
            u.setUltimoAcesso(LocalDateTime.now());
            return new Sessao(jwt.gerar(u.getId(), u.getEmpresaId()), u.isTrocarSenha());
        }));
        if (sessao == null) {
            limite.registrarFalha(emailNorm);
            throw new NegocioException(HttpStatus.UNAUTHORIZED, "E-mail ou senha incorretos.");
        }
        limite.limparFalhas(emailNorm);
        return sessao;
    }
}
