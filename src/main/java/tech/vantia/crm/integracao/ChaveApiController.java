package tech.vantia.crm.integracao;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

/** Chaves de API da empresa. Só o administrador gerencia. */
@RestController
@RequestMapping("/api/chaves")
@PreAuthorize("hasRole('SUPORTE')")
public class ChaveApiController {

    private final ChaveApiService service;

    public ChaveApiController(ChaveApiService service) {
        this.service = service;
    }

    @GetMapping
    public List<ChaveApiService.ChaveDto> listar() {
        return service.listar();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ChaveApiService.ChaveCriada criar(@Valid @RequestBody ChaveApiService.NovaChaveReq r) {
        return service.criar(r.nome());
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void revogar(@PathVariable Long id) {
        service.revogar(id);
    }
}
