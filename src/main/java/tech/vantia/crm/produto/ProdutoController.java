package tech.vantia.crm.produto;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@RestController
@RequestMapping("/api")
public class ProdutoController {

    private final ProdutoService produtos;
    private final PropostaService propostas;

    public ProdutoController(ProdutoService produtos, PropostaService propostas) {
        this.produtos = produtos;
        this.propostas = propostas;
    }

    @GetMapping("/produtos")
    public List<ProdutoService.ProdutoDto> listar(@RequestParam(defaultValue = "false") boolean inativos) {
        return produtos.listar(inativos);
    }

    @PostMapping("/produtos")
    @ResponseStatus(HttpStatus.CREATED)
    public ProdutoService.ProdutoDto criar(@Valid @RequestBody ProdutoService.ProdutoReq r) {
        return produtos.criar(r);
    }

    @PutMapping("/produtos/{id}")
    public ProdutoService.ProdutoDto atualizar(@PathVariable Long id, @Valid @RequestBody ProdutoService.ProdutoReq r) {
        return produtos.atualizar(id, r);
    }

    @GetMapping("/oportunidades/{id}/itens")
    public PropostaService.Itens itens(@PathVariable Long id) {
        return propostas.itens(id);
    }

    @PutMapping("/oportunidades/{id}/itens")
    public PropostaService.Itens salvarItens(@PathVariable Long id, @Valid @RequestBody PropostaService.ItensReq r) {
        return propostas.salvar(id, r);
    }

    @GetMapping("/oportunidades/{id}/proposta")
    public PropostaService.Proposta proposta(@PathVariable Long id) {
        return propostas.proposta(id);
    }

    /** Gestão aprova ou recusa o desconto: {"aprovar": true|false, "observacao": "..."} */
    @PostMapping("/oportunidades/{id}/aprovacao")
    public tech.vantia.crm.oportunidade.OportunidadeDto decidir(@PathVariable Long id, @RequestBody java.util.Map<String, Object> corpo) {
        return propostas.decidir(id, Boolean.TRUE.equals(corpo.get("aprovar")),
                corpo.get("observacao") == null ? null : String.valueOf(corpo.get("observacao")));
    }

    /** Descontos aguardando aprovação (gestão). */
    @GetMapping("/aprovacoes")
    public List<tech.vantia.crm.oportunidade.OportunidadeDto> aprovacoes() {
        return propostas.pendentes();
    }
}
