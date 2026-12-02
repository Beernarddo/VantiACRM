package tech.vantia.crm.distribuicao;

import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/distribuicao")
public class DistribuicaoController {

    private final DistribuicaoService service;

    public DistribuicaoController(DistribuicaoService service) {
        this.service = service;
    }

    @GetMapping
    public List<DistribuicaoService.RegraDto> listar() {
        return service.listar();
    }

    @PutMapping
    public List<DistribuicaoService.RegraDto> salvar(@RequestBody List<DistribuicaoService.RegraReq> regras) {
        return service.salvar(regras);
    }
}
