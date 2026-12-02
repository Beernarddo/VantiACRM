package tech.vantia.crm.meta;

import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/metas")
public class MetaController {

    private final MetaService service;

    public MetaController(MetaService service) {
        this.service = service;
    }

    /** mes = AAAA-MM (padrão: mês atual). */
    @GetMapping
    public MetaService.Ranking ranking(@RequestParam(required = false) String mes) {
        return service.ranking(mes);
    }

    @PutMapping("/{mes}")
    public MetaService.Ranking definir(@PathVariable String mes, @RequestBody List<MetaService.MetaReq> metas) {
        return service.definir(mes, metas);
    }
}
