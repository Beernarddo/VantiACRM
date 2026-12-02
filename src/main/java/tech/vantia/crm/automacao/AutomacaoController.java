package tech.vantia.crm.automacao;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/automacoes")
public class AutomacaoController {

    private final AutomacaoService service;

    public AutomacaoController(AutomacaoService service) {
        this.service = service;
    }

    @GetMapping
    public List<AutomacaoService.AutomacaoDto> listar() {
        return service.listar();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AutomacaoService.AutomacaoDto criar(@Valid @RequestBody AutomacaoService.AutomacaoReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public AutomacaoService.AutomacaoDto atualizar(@PathVariable Long id, @Valid @RequestBody AutomacaoService.AutomacaoReq r) {
        return service.atualizar(id, r);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }

    /** Roda agora as regras por tempo (parado, periodicidade) da sua empresa. */
    @PostMapping("/rodar")
    public Map<String, Integer> rodar() {
        return Map.of("criadas", service.rodarAgora());
    }
}
