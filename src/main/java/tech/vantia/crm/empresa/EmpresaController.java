package tech.vantia.crm.empresa;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/empresa")
public class EmpresaController {

    public record EmpresaReq(@Size(max = 160, message = "Nome muito longo.") String nome,
                             @Pattern(regexp = "^[\\d./\\-\\s]{0,20}$", message = "CNPJ inválido.") String documento) { }

    private final EmpresaService service;

    public EmpresaController(EmpresaService service) {
        this.service = service;
    }

    @GetMapping
    public EmpresaService.EmpresaDto minha() {
        return service.minha();
    }

    @PutMapping
    @PreAuthorize("hasRole('ADMIN')")
    public EmpresaService.EmpresaDto atualizar(@Valid @RequestBody EmpresaReq r) {
        return service.atualizar(r.nome(), r.documento());
    }
}
