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
}
