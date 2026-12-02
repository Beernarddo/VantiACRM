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

    public UsuarioService(UsuarioRepository repo, PasswordEncoder encoder) {
        this.repo = repo;
        this.encoder = encoder;
    }

    @Transactional(readOnly = true)
    public List<UsuarioDto> listar() {
        return repo.findAllByOrderByNomeAsc().stream().map(UsuarioDto::de).toList();
    }

    public ComSenhaProvisoria criar(String nome, String email, Papel papel) {
        String senha = SenhaPolitica.provisoria();
        Usuario u = new Usuario(nome.trim(), email, encoder.encode(senha), papel);
        u.setTrocarSenha(true);
        try {
            repo.saveAndFlush(u);
        } catch (DataIntegrityViolationException e) {
            // O e-mail é único no sistema todo, inclusive em outras empresas.
            throw new NegocioException(HttpStatus.CONFLICT, "Este e-mail já está em uso.");
        }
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
        if (nome != null && !nome.isBlank()) u.setNome(nome.trim());
        if (papel != null) u.setPapel(papel);
        if (ativo != null) u.setAtivo(ativo);
        return UsuarioDto.de(u);
    }

    public String redefinirSenha(Long id) {
        Usuario u = buscar(id);
        String senha = SenhaPolitica.provisoria();
        u.setSenhaHash(encoder.encode(senha));
        u.setTrocarSenha(true);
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
    }

    @Transactional(readOnly = true)
    public UsuarioDto eu() {
        return UsuarioDto.de(buscar(UsuarioLogado.atual().id()));
    }

    private Usuario buscar(Long id) {
        return repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
    }
}
