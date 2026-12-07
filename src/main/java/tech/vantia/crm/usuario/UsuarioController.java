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

    /** gestorId: gestor do time (0 = tirar do time; vazio = não muda). */
    public record AtualizarUsuarioReq(@Size(max = 120, message = "Nome muito longo.") String nome,
                                      Papel papel, Boolean ativo, Long gestorId) { }

    private final UsuarioService service;

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.auth.DoisFatoresService doisFatores;

    public UsuarioController(UsuarioService service) {
        this.service = service;
    }

    @GetMapping
    @PreAuthorize("hasAnyRole('ADMIN','GESTOR')")
    public List<UsuarioDto> listar() {
        return service.listar();
    }

    /** Nomes dos usuários ativos, para escolher responsável e filtrar (qualquer papel). */
    @GetMapping("/resumo")
    public List<tech.vantia.crm.comum.Ref> resumo() {
        // Gestor com time só escolhe/filtra pessoas da própria equipe.
        var escopo = tech.vantia.crm.auth.Acesso.Escopo.visivel();
        return service.listar().stream().filter(UsuarioDto::ativo).filter(u -> escopo.inclui(u.id()))
                .map(u -> new tech.vantia.crm.comum.Ref(u.id(), u.nome())).toList();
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
        service.atualizar(id, r.nome(), r.papel(), r.ativo());
        return service.definirGestor(id, r.gestorId());
    }

    /** Administrador desliga a verificação em duas etapas de quem perdeu o celular. */
    @DeleteMapping("/{id}/2fa")
    @org.springframework.security.access.prepost.PreAuthorize("hasRole('ADMIN')")
    public void desligar2fa(@PathVariable Long id) {
        doisFatores.desativarDe(id);
    }

    @PostMapping("/{id}/redefinir-senha")
    @PreAuthorize("hasRole('ADMIN')")
    public Map<String, String> redefinirSenha(@PathVariable Long id) {
        return Map.of("senhaProvisoria", service.redefinirSenha(id));
    }
}
