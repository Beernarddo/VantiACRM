package tech.vantia.crm.auth;

import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auditoria.AuditoriaService;
import tech.vantia.crm.comum.Cofre;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.QrCode;
import tech.vantia.crm.usuario.Usuario;
import tech.vantia.crm.usuario.UsuarioRepository;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

/**
 * Verificação em duas etapas (app autenticador). A pessoa liga em Meu perfil: lê o QR code, confirma
 * com um código e recebe 8 códigos de recuperação (cada um vale uma vez, para quando perder o celular).
 * O administrador da empresa pode desligar a de alguém que perdeu o acesso.
 */
@Service
@Transactional
public class DoisFatoresService {

    public record Inicio(String segredo, String qrSvg, String uri) { }
    public record Ativada(List<String> codigosRecuperacao) { }

    private final UsuarioRepository usuarios;
    private final Cofre cofre;
    private final PasswordEncoder encoder;
    private final AuditoriaService auditoria;

    public DoisFatoresService(UsuarioRepository usuarios, Cofre cofre, PasswordEncoder encoder, AuditoriaService auditoria) {
        this.usuarios = usuarios;
        this.cofre = cofre;
        this.encoder = encoder;
        this.auditoria = auditoria;
    }

    /** Gera um segredo novo (ainda desligado até confirmar com um código). */
    public Inicio iniciar() {
        Usuario u = eu();
        if (u.isTotpAtivo()) throw new NegocioException(HttpStatus.CONFLICT, "A verificação em duas etapas já está ligada.");
        String segredo = Totp.novoSegredo();
        u.setTotpSegredo(cofre.cifrar(segredo));
        String uri = Totp.uri(segredo, u.getEmail(), "Vantia CRM");
        return new Inicio(segredo, QrCode.svg(uri), uri);
    }

    public Ativada ativar(String codigo) {
        Usuario u = eu();
        if (u.isTotpAtivo()) throw new NegocioException(HttpStatus.CONFLICT, "A verificação em duas etapas já está ligada.");
        if (u.getTotpSegredo() == null) throw new NegocioException(HttpStatus.BAD_REQUEST, "Comece pelo QR code.");
        if (!Totp.confere(cofre.decifrar(u.getTotpSegredo()), codigo)) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Código não confere. Confira a hora do celular e digite o código atual.");
        }
        List<String> codigos = new ArrayList<>();
        List<String> hashes = new ArrayList<>();
        for (int i = 0; i < 8; i++) {
            String c = Cofre.aleatorio(6).replaceAll("[^A-Za-z0-9]", "x").substring(0, 8).toUpperCase(Locale.ROOT);
            c = c.substring(0, 4) + "-" + c.substring(4);
            codigos.add(c);
            hashes.add(Cofre.sha256Hex(c));
        }
        u.setTotpRecuperacao(cofre.cifrar(String.join(",", hashes)));
        u.setTotpAtivo(true);
        auditoria.registrar("2FA_ATIVADA", null);
        return new Ativada(codigos);
    }

    /** A própria pessoa desliga, confirmando a senha. */
    public void desativar(String senha) {
        Usuario u = eu();
        if (senha == null || !encoder.matches(senha, u.getSenhaHash())) {
            throw new NegocioException(HttpStatus.BAD_REQUEST, "Senha não confere.");
        }
        desligar(u);
        auditoria.registrar("2FA_DESATIVADA", null);
    }

    /** Administrador desliga a de outra pessoa (perdeu o celular e os códigos). */
    public void desativarDe(Long usuarioId) {
        Usuario u = usuarios.buscar(usuarioId).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
        desligar(u);
        auditoria.registrar("2FA_DESATIVADA", "De " + u.getNome() + " (pelo administrador)");
    }

    /** Confere código do app ou de recuperação (este é gasto). Usado no login, já na empresa da pessoa. */
    public boolean confere(Usuario u, String codigo) {
        if (!u.isTotpAtivo() || codigo == null) return false;
        if (Totp.confere(cofre.decifrar(u.getTotpSegredo()), codigo)) return true;
        String c = codigo.trim().toUpperCase(Locale.ROOT);
        if (c.length() == 8) c = c.substring(0, 4) + "-" + c.substring(4);
        String h = Cofre.sha256Hex(c);
        String guardados = cofre.decifrar(u.getTotpRecuperacao());
        if (guardados == null || guardados.isBlank()) return false;
        List<String> hashes = new ArrayList<>(Arrays.asList(guardados.split(",")));
        if (!hashes.remove(h)) return false;
        u.setTotpRecuperacao(cofre.cifrar(String.join(",", hashes)));
        return true;
    }

    private static void desligar(Usuario u) {
        u.setTotpAtivo(false);
        u.setTotpSegredo(null);
        u.setTotpRecuperacao(null);
    }

    private Usuario eu() {
        return usuarios.buscar(UsuarioLogado.atual().id()).orElseThrow(() -> NegocioException.naoEncontrado("Usuário"));
    }
}
