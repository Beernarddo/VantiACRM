package tech.vantia.crm.funil;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/funil/etapas")
public class FunilController {

    private final FunilService service;

    public FunilController(FunilService service) {
        this.service = service;
    }

    @GetMapping
    public List<FunilService.EtapaDto> etapas() {
        return service.etapas();
    }

    /** Campos que podem ser exigidos numa etapa (fixos + personalizados da oportunidade). */
    @GetMapping("/campos")
    public List<tech.vantia.crm.oportunidade.CamposDaOportunidade.Campo> campos() {
        return service.camposDisponiveis();
    }

    @PutMapping("/{id}/regras")
    public FunilService.EtapaDto regras(@PathVariable Long id, @RequestBody FunilService.RegrasReq r) {
        return service.salvarRegras(id, r);
    }

    @PutMapping
    @PreAuthorize("hasRole('ADMIN')")
    public List<FunilService.EtapaDto> salvar(@RequestBody List<FunilService.EtapaReq> etapas) {
        return service.salvar(etapas);
    }
}
