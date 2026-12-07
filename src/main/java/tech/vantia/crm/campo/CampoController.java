package tech.vantia.crm.campo;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/campos")
public class CampoController {

    private final CampoService service;

    public CampoController(CampoService service) {
        this.service = service;
    }

    /** entidade: CLIENTE, CONTATO, LEAD, OPORTUNIDADE (sem ela, todos). Qualquer usuário lê. */
    @GetMapping
    public List<CampoService.CampoDto> listar(@RequestParam(required = false) CampoPersonalizado.Entidade entidade) {
        return service.listar(entidade);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @PreAuthorize("hasRole('SUPORTE')")
    public CampoService.CampoDto criar(@Valid @RequestBody CampoService.CampoReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasRole('SUPORTE')")
    public CampoService.CampoDto atualizar(@PathVariable Long id, @Valid @RequestBody CampoService.CampoReq r) {
        return service.atualizar(id, r);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @PreAuthorize("hasRole('SUPORTE')")
    public void remover(@PathVariable Long id) {
        service.remover(id);
    }
}
