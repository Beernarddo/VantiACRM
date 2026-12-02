package tech.vantia.crm.painel;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;

@RestController
@RequestMapping("/api")
public class PainelController {

    private final PainelService service;
    private final VisaoGeralService visaoGeral;

    public PainelController(PainelService service, VisaoGeralService visaoGeral) {
        this.service = service;
        this.visaoGeral = visaoGeral;
    }

    /** de/ate opcionais (sem eles = todo o período). */
    @GetMapping("/visao-geral")
    public VisaoGeralService.VisaoGeral visaoGeral(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate,
            @RequestParam(required = false) Long responsavelId) {
        return visaoGeral.calcular(de, ate, responsavelId);
    }

    @GetMapping("/painel")
    public PainelService.Painel painel() {
        return service.painel();
    }

    @GetMapping("/relatorios/vendas")
    public PainelService.Relatorio relatorio(@RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                             @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate) {
        return service.relatorio(de, ate);
    }

    @org.springframework.beans.factory.annotation.Autowired
    private tech.vantia.crm.oportunidade.InspecaoService inspecao;

    /** Inspeção do pipeline: o que mudou no período (padrão: últimos 7 dias). */
    @GetMapping("/relatorios/inspecao")
    public tech.vantia.crm.oportunidade.InspecaoService.Inspecao inspecao(
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate,
            @RequestParam(required = false) Long responsavelId) {
        return inspecao.inspecionar(de, ate, responsavelId);
    }
}
