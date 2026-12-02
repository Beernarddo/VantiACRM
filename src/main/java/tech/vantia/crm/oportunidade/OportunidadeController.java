package tech.vantia.crm.oportunidade;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;

import java.util.List;
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;
import java.util.Map;

@RestController
@RequestMapping("/api/oportunidades")
public class OportunidadeController {

    private final OportunidadeService service;

    public OportunidadeController(OportunidadeService service) {
        this.service = service;
    }

    @GetMapping("/quadro")
    public List<OportunidadeService.ColunaDto> quadro(@RequestParam(required = false) Long responsavelId) {
        return service.quadro(responsavelId);
    }

    /** status: ABERTA, GANHA, PERDIDA ou TODAS (padrão). de/ate = data de inclusão. */
    @GetMapping
    public Pagina<OportunidadeDto> pesquisar(@RequestParam(required = false) String status,
                                             @RequestParam(required = false) String q,
                                             @RequestParam(required = false) Long responsavelId,
                                             @RequestParam(required = false) Long etapaId,
                                             @RequestParam(required = false) String produto,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate,
                                             @RequestParam(required = false) Integer pagina) {
        return service.pesquisar(new OportunidadeService.Filtro(status, q, responsavelId, etapaId, produto, de, ate), pagina);
    }

    @GetMapping("/resumo")
    public OportunidadeService.Resumo resumo(@RequestParam(required = false) String q,
                                             @RequestParam(required = false) Long responsavelId,
                                             @RequestParam(required = false) Long etapaId,
                                             @RequestParam(required = false) String produto,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate de,
                                             @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate ate) {
        return service.resumo(new OportunidadeService.Filtro(null, q, responsavelId, etapaId, produto, de, ate));
    }

    @org.springframework.beans.factory.annotation.Autowired
    private PrioridadeService prioridades;

    /** "Comece por estas": as abertas que mais pedem atenção hoje, com o motivo. */
    @GetMapping("/prioridades")
    public List<PrioridadeService.Prioridade> prioridades(@RequestParam(required = false) Long responsavelId) {
        return prioridades.doDia(responsavelId);
    }

    @GetMapping("/produtos")
    public List<String> produtos() {
        return service.produtos();
    }

    @GetMapping("/{id}")
    public OportunidadeService.Detalhe detalhe(@PathVariable Long id) {
        return service.detalhe(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OportunidadeDto criar(@Valid @RequestBody OportunidadeService.OportunidadeReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public OportunidadeDto atualizar(@PathVariable Long id, @Valid @RequestBody OportunidadeService.OportunidadeReq r) {
        return service.atualizar(id, r);
    }

    @PostMapping("/{id}/etapa")
    public OportunidadeDto mover(@PathVariable Long id, @RequestBody Map<String, Long> corpo) {
        return service.mover(id, corpo.get("etapaId"));
    }

    /** Categoria da previsão: PIPELINE, MELHOR_CASO, COMPROMISSO ou OMITIDA. */
    @PutMapping("/{id}/categoria")
    public OportunidadeDto categoria(@PathVariable Long id, @RequestBody Map<String, String> corpo) {
        Oportunidade.Categoria c;
        try {
            c = Oportunidade.Categoria.valueOf(String.valueOf(corpo.get("categoria")));
        } catch (IllegalArgumentException e) {
            throw new tech.vantia.crm.comum.NegocioException(org.springframework.http.HttpStatus.BAD_REQUEST, "Categoria inválida.");
        }
        return service.categoria(id, c);
    }

    @PostMapping("/{id}/ganhar")
    public OportunidadeDto ganhar(@PathVariable Long id) {
        return service.ganhar(id);
    }

    @PostMapping("/{id}/perder")
    public OportunidadeDto perder(@PathVariable Long id, @RequestBody Map<String, String> corpo) {
        return service.perder(id, corpo.get("motivo"), corpo.get("detalhe"));
    }

    @PostMapping("/{id}/reabrir")
    public OportunidadeDto reabrir(@PathVariable Long id) {
        return service.reabrir(id);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }
}
