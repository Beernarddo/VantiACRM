package tech.vantia.crm.relacionamento;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api")
public class RelacionamentoController {

    private final RelacionamentoService service;
    private final BuscaService busca;

    public RelacionamentoController(RelacionamentoService service, BuscaService busca) {
        this.service = service;
        this.busca = busca;
    }

    /** Prospecção > Buscar: clientes, leads e contatos por nome, CNPJ, e-mail ou telefone. */
    @GetMapping("/crm/busca")
    public BuscaService.Resultado buscar(@RequestParam(required = false) String q) {
        return busca.buscar(q);
    }

    /** Tipos de contato, motivos, faróis e periodicidades (as listas do Nexo). */
    @GetMapping("/crm/opcoes")
    public Map<String, Object> opcoes() {
        return OpcoesCrm.todas();
    }

    @PostMapping("/organizacoes/{id}/relacionamentos")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Long> registrar(@PathVariable Long id, @Valid @RequestBody RelacionamentoService.RelacionamentoReq r) {
        return Map.of("id", service.registrar(id, r));
    }

    @PutMapping("/relacionamentos/{id}")
    public Map<String, Boolean> editar(@PathVariable Long id, @Valid @RequestBody RelacionamentoService.RelacionamentoReq r) {
        service.editar(id, r);
        return Map.of("ok", true);
    }

    @DeleteMapping("/relacionamentos/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
