package tech.vantia.crm.usuario;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/usuarios")
public class UsuarioController {

    public record NovoUsuarioReq(
            @NotBlank(message = "Informe o nome.") @Size(max = 120, message = "Nome muito longo.") String nome,
            @NotBlank(message = "Informe o e-mail.") @Email(message = "E-mail inválido.") @Size(max = 160) String email,
            @NotNull(message = "Escolha o papel.") Papel papel) { }

    public record AtualizarUsuarioReq(@Size(max = 120, message = "Nome muito longo.") String nome,
                                      Papel papel, Boolean ativo) { }

    private final UsuarioService service;

    public UsuarioController(UsuarioService service) {
        this.service = service;
    }

    @GetMapping
    @PreAuthorize("hasAnyRole('ADMIN','GESTOR')")
    public List<UsuarioDto> listar() {
        return service.listar();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @PreAuthorize("hasRole('ADMIN')")
    public UsuarioService.ComSenhaProvisoria criar(@Valid @RequestBody NovoUsuarioReq r) {
        return service.criar(r.nome(), r.email(), r.papel());
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasRole('ADMIN')")
    public UsuarioDto atualizar(@PathVariable Long id, @Valid @RequestBody AtualizarUsuarioReq r) {
        return service.atualizar(id, r.nome(), r.papel(), r.ativo());
    }

    @PostMapping("/{id}/redefinir-senha")
    @PreAuthorize("hasRole('ADMIN')")
    public Map<String, String> redefinirSenha(@PathVariable Long id) {
        return Map.of("senhaProvisoria", service.redefinirSenha(id));
    }
}
