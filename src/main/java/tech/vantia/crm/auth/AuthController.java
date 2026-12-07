package tech.vantia.crm.auth;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/publico")
public class AuthController {

    public record CadastroReq(
            @NotBlank(message = "Informe o nome da empresa.") @Size(max = 160, message = "Nome da empresa muito longo.") String empresa,
            @NotBlank(message = "Informe seu nome.") @Size(max = 120, message = "Nome muito longo.") String nome,
            @NotBlank(message = "Informe seu e-mail.") @Email(message = "E-mail inválido.") @Size(max = 160) String email,
            @NotBlank(message = "Informe uma senha.") String senha,
            @Size(max = 20) String segmento) { }

    public record EntrarReq(
            @NotBlank(message = "Informe seu e-mail.") String email,
            @NotBlank(message = "Informe sua senha.") String senha) { }

    private final AuthService auth;

    public AuthController(AuthService auth) {
        this.auth = auth;
    }

    @PostMapping("/cadastro")
    public AuthService.Sessao cadastrar(@Valid @RequestBody CadastroReq r) {
        return auth.cadastrar(r.empresa(), r.nome(), r.email(), r.senha(), r.segmento());
    }

    /** Modelos de negócio para escolher na criação da conta. */
    @GetMapping("/segmentos")
    public java.util.List<tech.vantia.crm.empresa.Segmento.Info> segmentos() {
        return java.util.Arrays.stream(tech.vantia.crm.empresa.Segmento.values()).map(tech.vantia.crm.empresa.Segmento::info).toList();
    }

    @PostMapping("/entrar")
    public AuthService.Sessao entrar(@Valid @RequestBody EntrarReq r) {
        return auth.entrar(r.email(), r.senha());
    }

    public record CodigoReq(@NotBlank String desafio, @NotBlank(message = "Digite o código.") String codigo) { }
    public record EsqueciReq(@NotBlank(message = "Informe seu e-mail.") String email) { }
    public record RedefinirReq(@NotBlank String token, @NotBlank(message = "Informe a nova senha.") String senha) { }

    /** Segundo passo do login com verificação em duas etapas. */
    @PostMapping("/entrar/2fa")
    public AuthService.Sessao entrarComCodigo(@Valid @RequestBody CodigoReq r) {
        return auth.entrarComCodigo(r.desafio(), r.codigo());
    }

    /** Sempre 200 (não revela se o e-mail tem conta). */
    @PostMapping("/esqueci")
    public java.util.Map<String, Boolean> esqueci(@Valid @RequestBody EsqueciReq r) {
        auth.esqueciSenha(r.email());
        return java.util.Map.of("ok", true);
    }

    @PostMapping("/redefinir")
    public java.util.Map<String, Boolean> redefinir(@Valid @RequestBody RedefinirReq r) {
        auth.redefinirSenha(r.token(), r.senha());
        return java.util.Map.of("ok", true);
    }
}
