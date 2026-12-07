package tech.vantia.crm.auditoria;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;

import java.time.LocalDate;
import java.util.Map;

/** Configurações › Auditoria (só administrador). */
@RestController
@RequestMapping("/api/auditoria")
@PreAuthorize("hasRole('SUPORTE')")
public class AuditoriaController {

    private final AuditoriaService service;

    public AuditoriaController(AuditoriaService service) {
        this.service = service;
    }

    @GetMapping
    public Pagina<AuditoriaService.Registro> listar(@RequestParam(required = false) String acao,
                                                    @RequestParam(required = false) Long usuarioId,
                                                    @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                                    @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate,
                                                    @RequestParam(required = false) Integer pagina) {
        return service.listar(acao, usuarioId, de, ate, pagina);
    }

    @GetMapping("/acoes")
    public Map<String, String> acoes() {
        return AuditoriaService.ACOES;
    }
}
