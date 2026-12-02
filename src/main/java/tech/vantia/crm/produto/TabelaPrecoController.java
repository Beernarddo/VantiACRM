package tech.vantia.crm.produto;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api/tabelas-preco")
public class TabelaPrecoController {

    private final TabelaPrecoService service;

    public TabelaPrecoController(TabelaPrecoService service) {
        this.service = service;
    }

    @GetMapping
    public List<TabelaPrecoService.Resumo> listar() {
        return service.listar();
    }

    @GetMapping("/{id}")
    public TabelaPrecoService.Tabela detalhe(@PathVariable Long id) {
        return service.detalhe(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public TabelaPrecoService.Tabela criar(@Valid @RequestBody TabelaPrecoService.TabelaReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public TabelaPrecoService.Tabela atualizar(@PathVariable Long id, @Valid @RequestBody TabelaPrecoService.TabelaReq r) {
        return service.atualizar(id, r);
    }

    @PostMapping("/{id}/duplicar")
    @ResponseStatus(HttpStatus.CREATED)
    public TabelaPrecoService.Tabela duplicar(@PathVariable Long id) {
        return service.duplicar(id);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
