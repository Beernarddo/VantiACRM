package tech.vantia.crm.previsao;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/previsao")
public class PrevisaoController {

    private final PrevisaoService service;

    public PrevisaoController(PrevisaoService service) {
        this.service = service;
    }

    /** mes = AAAA-MM (padrão: mês atual). */
    @GetMapping
    public PrevisaoService.Previsao calcular(@RequestParam(required = false) String mes,
                                             @RequestParam(required = false) Long responsavelId) {
        return service.calcular(mes, responsavelId);
    }

    /** Ajuste do gestor. {"valor": null} remove o ajuste. */
    @PutMapping("/{mes}/ajustes/{usuarioId}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void ajustar(@PathVariable String mes, @PathVariable Long usuarioId, @RequestBody PrevisaoService.AjusteReq r) {
        service.ajustar(mes, usuarioId, r);
    }
}
