package tech.vantia.crm.atividade;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;

import java.util.Map;

@RestController
@RequestMapping("/api/atividades")
public class AtividadeController {

    private final AtividadeService service;

    public AtividadeController(AtividadeService service) {
        this.service = service;
    }

    /** filtro: atrasadas, hoje (padrão), proximas, sem-prazo, concluidas. */
    @GetMapping
    public Pagina<AtividadeDto> listar(@RequestParam(required = false) String filtro,
                                       @RequestParam(required = false) Long responsavelId,
                                       @RequestParam(required = false) Integer pagina) {
        return service.listar(filtro, responsavelId, pagina);
    }

    @GetMapping("/calendario")
    public java.util.List<AtividadeDto> calendario(
            @RequestParam @org.springframework.format.annotation.DateTimeFormat(iso = org.springframework.format.annotation.DateTimeFormat.ISO.DATE) java.time.LocalDate de,
            @RequestParam @org.springframework.format.annotation.DateTimeFormat(iso = org.springframework.format.annotation.DateTimeFormat.ISO.DATE) java.time.LocalDate ate,
            @RequestParam(required = false) Long responsavelId) {
        return service.calendario(de, ate, responsavelId);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public AtividadeDto criar(@Valid @RequestBody AtividadeService.AtividadeReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public AtividadeDto atualizar(@PathVariable Long id, @Valid @RequestBody AtividadeService.AtividadeReq r) {
        return service.atualizar(id, r);
    }

    @PostMapping("/{id}/concluir")
    public AtividadeDto concluir(@PathVariable Long id, @RequestBody(required = false) Map<String, Boolean> corpo) {
        boolean concluida = corpo == null || !Boolean.FALSE.equals(corpo.get("concluida"));
        return service.concluir(id, concluida);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
