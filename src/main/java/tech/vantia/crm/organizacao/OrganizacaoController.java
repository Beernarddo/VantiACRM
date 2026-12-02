package tech.vantia.crm.organizacao;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import tech.vantia.crm.comum.Pagina;

/** Clientes (empresas para quem a equipe vende). O endereço da API continua /api/organizacoes. */
@RestController
@RequestMapping("/api/organizacoes")
public class OrganizacaoController {

    private final OrganizacaoService service;

    public OrganizacaoController(OrganizacaoService service) {
        this.service = service;
    }

    /** farol: Verde, Amarelo, Vermelho, Roxo ou SEM. situacao: PROSPECT, CLIENTE, INATIVO. */
    @GetMapping
    public Pagina<OrganizacaoService.OrganizacaoDto> pesquisar(@RequestParam(required = false) String q,
                                                              @RequestParam(required = false) Long responsavelId,
                                                              @RequestParam(required = false) String situacao,
                                                              @RequestParam(required = false) String farol,
                                                              @RequestParam(defaultValue = "false") boolean semContato30,
                                                              @RequestParam(defaultValue = "false") boolean foraDaPeriodicidade,
                                                              @RequestParam(required = false) Integer pagina) {
        return service.pesquisar(new OrganizacaoService.Filtro(q, responsavelId, situacao, farol, semContato30, foraDaPeriodicidade), pagina);
    }

    @GetMapping("/resumo")
    public OrganizacaoService.Resumo resumo(@RequestParam(required = false) String q,
                                            @RequestParam(required = false) Long responsavelId,
                                            @RequestParam(required = false) String situacao) {
        return service.resumo(new OrganizacaoService.Filtro(q, responsavelId, situacao, null, false, false));
    }

    @GetMapping("/{id}")
    public OrganizacaoService.OrganizacaoDetalhe detalhe(@PathVariable Long id) {
        return service.detalhe(id);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public OrganizacaoService.OrganizacaoDto criar(@Valid @RequestBody OrganizacaoService.OrganizacaoReq r) {
        return service.criar(r);
    }

    @PutMapping("/{id}")
    public OrganizacaoService.OrganizacaoDto atualizar(@PathVariable Long id, @Valid @RequestBody OrganizacaoService.OrganizacaoReq r) {
        return service.atualizar(id, r);
    }

    @PutMapping("/{id}/pos-venda")
    public OrganizacaoService.OrganizacaoDto posVenda(@PathVariable Long id, @Valid @RequestBody OrganizacaoService.PosVendaReq r) {
        return service.atualizarPosVenda(id, r);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void excluir(@PathVariable Long id) {
        service.excluir(id);
    }

    public record MesclarReq(Long duplicadoId) { }

    /** Junta o cadastro duplicado neste (gestão). */
    @PostMapping("/{id}/mesclar")
    public OrganizacaoService.Mesclagem mesclar(@PathVariable Long id, @RequestBody MesclarReq r) {
        return service.mesclar(id, r.duplicadoId());
    }

    /** Define a matriz (empresa-mãe): {"matrizId": 12} ou {"matrizId": null} para tirar. */
    @PutMapping("/{id}/matriz")
    public OrganizacaoService.OrganizacaoDto matriz(@PathVariable Long id, @RequestBody java.util.Map<String, Long> corpo) {
        return service.definirMatriz(id, corpo.get("matrizId"));
    }
}
