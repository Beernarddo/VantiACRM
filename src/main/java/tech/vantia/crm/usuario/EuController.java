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

    /** suporteVantia: nome de quem da Vantia está na conta como suporte (mostra a faixa "voltar"). */
    public record EuDto(UsuarioDto usuario, EmpresaService.EmpresaDto empresa, String suporteVantia) { }

    public record CodigoReq(@NotBlank(message = "Digite o código do app.") String codigo) { }
    public record SenhaConfirmaReq(String senha) { }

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
        return new EuDto(usuarios.eu(), empresas.minha(), tech.vantia.crm.auth.UsuarioLogado.atual().suporteVantia());
    }

    @PutMapping
    public UsuarioDto alterarNome(@Valid @RequestBody NomeReq r) {
        return usuarios.alterarMeuNome(r.nome());
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.auth.DoisFatoresService doisFatores;

    @PostMapping("/2fa")
    public tech.vantia.crm.auth.DoisFatoresService.Inicio iniciar2fa() {
        return doisFatores.iniciar();
    }

    @PostMapping("/2fa/ativar")
    public tech.vantia.crm.auth.DoisFatoresService.Ativada ativar2fa(@Valid @RequestBody CodigoReq r) {
        return doisFatores.ativar(r.codigo());
    }

    @PostMapping("/2fa/desativar")
    public Map<String, Boolean> desativar2fa(@RequestBody SenhaConfirmaReq r) {
        doisFatores.desativar(r.senha());
        return Map.of("ok", true);
    }

    @PutMapping("/senha")
    public ResponseEntity<Map<String, Boolean>> trocarSenha(@Valid @RequestBody SenhaReq r) {
        usuarios.trocarMinhaSenha(r.atual(), r.nova());
        return ResponseEntity.ok(Map.of("ok", true));
    }
}
