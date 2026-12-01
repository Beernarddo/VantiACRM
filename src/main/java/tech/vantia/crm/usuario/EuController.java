package tech.vantia.crm.usuario;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.empresa.EmpresaService;

import java.util.Map;

/** O usuário logado: seus dados, a empresa dele e a troca de senha. */
@RestController
@RequestMapping("/api/eu")
public class EuController {

    public record EuDto(UsuarioDto usuario, EmpresaService.EmpresaDto empresa) { }

    public record NomeReq(@NotBlank(message = "Informe o nome.") @Size(max = 120, message = "Nome muito longo.") String nome) { }

    public record SenhaReq(@NotBlank(message = "Informe a senha atual.") String atual,
                           @NotBlank(message = "Informe a nova senha.") String nova) { }

    private final UsuarioService usuarios;
    private final EmpresaService empresas;

    public EuController(UsuarioService usuarios, EmpresaService empresas) {
        this.usuarios = usuarios;
        this.empresas = empresas;
    }

    @GetMapping
    public EuDto eu() {
        return new EuDto(usuarios.eu(), empresas.minha());
    }

    @PutMapping
    public UsuarioDto alterarNome(@Valid @RequestBody NomeReq r) {
        return usuarios.alterarMeuNome(r.nome());
    }

    @PutMapping("/senha")
    public ResponseEntity<Map<String, Boolean>> trocarSenha(@Valid @RequestBody SenhaReq r) {
        usuarios.trocarMinhaSenha(r.atual(), r.nova());
        return ResponseEntity.ok(Map.of("ok", true));
    }
}
