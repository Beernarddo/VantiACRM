package tech.vantia.crm.contato;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;

@RestController
@RequestMapping("/api/contatos")
public class ContatoController {

    private final ContatoService service;

    public ContatoController(ContatoService service) {
        this.service = service;
    }

    @GetMapping
    public Pagina<ContatoDto> pesquisar(@RequestParam(required = false) String q,
                                        @RequestParam(required = false) Integer pagina) {
        return service.pesquisar(q, pagina);
    }

    @GetMapping("/{id}")
    public ContatoService.ContatoDetalhe detalhe(@PathVariable Long id) {
        return service.detalhe(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public ContatoDto criar(@Valid @RequestBody ContatoService.ContatoReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public ContatoDto atualizar(@PathVariable Long id, @Valid @RequestBody ContatoService.ContatoReq r) {
        return service.atualizar(id, r);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
