package tech.vantia.crm.usuario;

import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.SenhaPolitica;
import tech.vantia.crm.auth.UsuarioLogado;
import tech.vantia.crm.comum.NegocioException;

import java.util.List;

/** Usuários da empresa logada. O filtro de empresa vem do Hibernate (ver TenantContext). */
@Service
@Transactional
public class UsuarioService {

    public record ComSenhaProvisoria(UsuarioDto usuario, String senhaProvisoria) { }

    private final UsuarioRepository repo;
    private final PasswordEncoder encoder;
    private final tech.vantia.crm.auditoria.AuditoriaService auditoria;

    public UsuarioService(UsuarioRepository repo, PasswordEncoder encoder, tech.vantia.crm.auditoria.AuditoriaService auditoria) {
        this.repo = repo;
        this.encoder = encoder;
        this.auditoria = auditoria;
    }

    @Transactional(readOnly = true)
    public List<UsuarioDto> listar() {
        return repo.findAllByOrderByNomeAsc().stream().map(UsuarioDto::de).toList();
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.plano.PlanoService planos;

    /** Limite de usuários ativos do plano da empresa (Console Vantia). */
    private void exigirVaga() {
        Integer max = planos.liberado(UsuarioLogado.atual().empresaId()).maxUsuarios();
        if (max != null && repo.countByAtivoTrue() >= max) {
            throw new NegocioException(HttpStatus.CONFLICT, "O plano da sua empresa permite até " + max
                    + " usuários ativos. Desative alguém ou fale com a Vantia Tech para aumentar.");
        }
    }

    public ComSenhaProvisoria criar(String nome, String email, Papel papel) {
        exigirVaga();
        String senha = SenhaPolitica.provisoria();
        Usuario u = new Usuario(nome.trim(), email, encoder.encode(senha), papel);
        u.setTrocarSenha(true);
        try {
            repo.saveAndFlush(u);
        } catch (DataIntegrityViolationException e) {
            // O e-mail é único no sistema todo, inclusive em outras empresas.
            throw new NegocioException(HttpStatus.CONFLICT, "Este e-mail já está em uso.");
        }
        auditoria.registrar("USUARIO_CRIADO", u.getNome() + " (" + u.getEmail() + ", " + papel + ")");
        return new ComSenhaProvisoria(UsuarioDto.de(u), senha);
    }

    /** Time: gestorId = id de um gestor ativo, ou 0 para tirar do time. null = não muda. */
    public UsuarioDto definirGestor(Long id, Long gestorId) {
        Usuario u = buscar(id);
        if (gestorId == null) return UsuarioDto.de(u);
        if (gestorId == 0) { u.setGestorId(null); return UsuarioDto.de(u); }
        if (gestorId.equals(u.getId())) throw new NegocioException(HttpStatus.BAD_REQUEST, "A pessoa não pode ser gestora de si mesma.");
        Usuario g = buscar(gestorId);
        if (g.getPapel() != Papel.GESTOR || !g.isAtivo()) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Escolha um gestor ativo para o time.");
        }
        u.setGestorId(g.getId());
        return UsuarioDto.de(u);
    }

    public UsuarioDto atualizar(Long id, String nome, Papel papel, Boolean ativo) {
        Usuario u = buscar(id);
        UsuarioLogado eu = UsuarioLogado.atual();
        boolean eraAdminAtivo = u.getPapel() == Papel.ADMIN && u.isAtivo();
        boolean deixaDeSerAdmin = (papel != null && papel != Papel.ADMIN) || Boolean.FALSE.equals(ativo);

        if (u.getId().equals(eu.id()) && Boolean.FALSE.equals(ativo)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Você não pode desativar o seu próprio acesso.");
        }
        if (eraAdminAtivo && deixaDeSerAdmin && repo.countByPapelAndAtivoTrue(Papel.ADMIN) <= 1) {
            throw new NegocioException(HttpStatus.BAD_REQUEST,
                    "A empresa precisa de pelo menos um administrador ativo.");
        }
        List<String> mudou = new java.util.ArrayList<>();
        if (papel != null && papel != u.getPapel()) mudou.add("papel " + u.getPapel() + " → " + papel);
        if (ativo != null && ativo != u.isAtivo()) mudou.add(ativo ? "reativado" : "desativado");
        if (nome != null && !nome.isBlank() && !nome.trim().equals(u.getNome())) mudou.add("nome");
        if (Boolean.TRUE.equals(ativo) && !u.isAtivo()) exigirVaga();
        if (nome != null && !nome.isBlank()) u.setNome(nome.trim());
        if (papel != null) u.setPapel(papel);
        if (ativo != null) u.setAtivo(ativo);
        if (!mudou.isEmpty()) auditoria.registrar("USUARIO_ALTERADO", u.getNome() + ": " + String.join(", ", mudou));
        return UsuarioDto.de(u);
    }

    public String redefinirSenha(Long id) {
        Usuario u = buscar(id);
        String senha = SenhaPolitica.provisoria();
        u.setSenhaHash(encoder.encode(senha));
        u.setTrocarSenha(true);
        auditoria.registrar("USUARIO_SENHA", "Para " + u.getNome());
        return senha;
    }

    public UsuarioDto alterarMeuNome(String nome) {
        Usuario u = buscar(UsuarioLogado.atual().id());
        u.setNome(nome.trim());
        return UsuarioDto.de(u);
    }

    public void trocarMinhaSenha(String atual, String nova) {
        Usuario u = buscar(UsuarioLogado.atual().id());
        if (!encoder.matches(atual, u.getSenhaHash())) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "A senha atual não confere.");
        }
        SenhaPolitica.validar(nova);
        if (encoder.matches(nova, u.getSenhaHash())) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "A nova senha precisa ser diferente da atual.");
        }
        u.setSenhaHash(encoder.encode(nova));
        u.setTrocarSenha(false);
        auditoria.registrar("SENHA_TROCADA", null);
    }

    @Transactional(readOnly = true)
    public UsuarioDto eu() {
        return UsuarioDto.de(buscar(UsuarioLogado.atual().id()));
    }

    private Usuario buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
    }
}
