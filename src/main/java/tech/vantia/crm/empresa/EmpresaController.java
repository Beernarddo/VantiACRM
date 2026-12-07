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

    @GetMapping("/descontos")
    public EmpresaService.Descontos descontos() {
        return service.descontos();
    }

    @PutMapping("/descontos")
    @PreAuthorize("hasRole('ADMIN')")
    public EmpresaService.Descontos salvarDescontos(@RequestBody EmpresaService.Descontos d) {
        return service.salvarDescontos(d);
    }

    @GetMapping("/personalizacao")
    public Personalizacao personalizacao() {
        return service.personalizacao();
    }

    /** Personalização e modelo do negócio: só a Vantia (sessão de suporte, pelo Console). */
    @PutMapping("/personalizacao")
    @PreAuthorize("hasRole('SUPORTE')")
    public EmpresaService.EmpresaDto salvarPersonalizacao(@RequestBody Personalizacao p) {
        return service.salvarPersonalizacao(p);
    }

    /** Opções da tela de personalização: módulos e campos que podem mudar. */
    @GetMapping("/personalizacao/opcoes")
    public java.util.Map<String, Object> opcoes() {
        return java.util.Map.of("modulos", Personalizacao.MODULOS, "campos", Personalizacao.CAMPOS,
                "segmentos", java.util.Arrays.stream(Segmento.values()).map(Segmento::info).toList());
    }

    @PostMapping("/segmento")
    @PreAuthorize("hasRole('SUPORTE')")
    public EmpresaService.EmpresaDto aplicarSegmento(@RequestBody EmpresaService.AplicarReq r) {
        return service.aplicarSegmento(r);
    }

    @PutMapping
    @PreAuthorize("hasRole('ADMIN')")
    public EmpresaService.EmpresaDto atualizar(@Valid @RequestBody EmpresaReq r) {
        return service.atualizar(r.nome(), r.documento());
    }
}
