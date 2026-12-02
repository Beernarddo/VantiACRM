package tech.vantia.crm.perda;

import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/motivos-perda")
public class MotivoPerdaController {

    private final MotivoPerdaService service;

    public MotivoPerdaController(MotivoPerdaService service) {
        this.service = service;
    }

    @GetMapping
    public List<MotivoPerdaService.MotivoDto> listar(@RequestParam(defaultValue = "false") boolean inativos) {
        return service.listar(inativos);
    }

    @PutMapping
    public List<MotivoPerdaService.MotivoDto> salvar(@RequestBody List<MotivoPerdaService.MotivoReq> lista) {
        return service.salvar(lista);
    }
}
