package tech.vantia.crm.lead;

import jakarta.validation.Valid;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;
import tech.vantia.crm.oportunidade.OportunidadeDto;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/leads")
public class LeadController {

    private final LeadService service;

    public LeadController(LeadService service) {
        this.service = service;
    }

    /** status: NOVO, EM_CONTATO, QUALIFICADO, CONVERTIDO, DESCARTADO ou TODOS (padrão). de/ate = inclusão. */
    @GetMapping
    public Pagina<LeadService.LeadDto> pesquisar(@RequestParam(required = false) String status,
                                                 @RequestParam(required = false) String q,
                                                 @RequestParam(required = false) Long responsavelId,
                                                 @RequestParam(required = false) String interesse,
                                                 @RequestParam(required = false) String campanha,
                                                 @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                                 @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate,
                                                 @RequestParam(required = false) Integer pagina,
                                                 @RequestParam(required = false) String ordem) {
        var f = new LeadService.Filtro(status, q, responsavelId, interesse, campanha, de, ate);
        return "nota".equals(ordem) ? service.pesquisarPorNota(f, pagina) : service.pesquisar(f, pagina);
    }

    @org.springframework.beans.factory.annotation.Autowired
    private PontuacaoService pontuacao;

    /** Regras da nota do lead e os campos que elas podem usar. */
    @GetMapping("/pontuacao")
    public Map<String, Object> pontuacao() {
        return Map.of("regras", pontuacao.listar(), "campos", pontuacao.camposDisponiveis());
    }

    @PutMapping("/pontuacao")
    public List<PontuacaoService.RegraDto> salvarPontuacao(@RequestBody List<PontuacaoService.RegraReq> regras) {
        return pontuacao.salvar(regras);
    }

    @GetMapping("/resumo")
    public LeadService.Resumo resumo(@RequestParam(required = false) String q,
                                     @RequestParam(required = false) Long responsavelId,
                                     @RequestParam(required = false) String interesse,
                                     @RequestParam(required = false) String campanha,
                                     @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                     @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate) {
        return service.resumo(new LeadService.Filtro(null, q, responsavelId, interesse, campanha, de, ate));
    }

    @GetMapping("/opcoes")
    public Map<String, List<String>> opcoes() {
        return service.opcoes();
    }

    @GetMapping("/{id}")
    public LeadService.LeadDto detalhe(@PathVariable Long id) {
        return service.detalhe(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public LeadService.LeadDto criar(@Valid @RequestBody LeadService.LeadReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public LeadService.LeadDto atualizar(@PathVariable Long id, @Valid @RequestBody LeadService.LeadReq r) {
        return service.atualizar(id, r);
    }

    @PostMapping("/{id}/converter")
    public OportunidadeDto converter(@PathVariable Long id, @Valid @RequestBody(required = false) LeadService.ConverterReq r) {
        return service.converter(id, r);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
