package tech.vantia.crm.produto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.vantia.crm.auth.Acesso;
import tech.vantia.crm.comum.NegocioException;
import tech.vantia.crm.comum.Referencias;

import java.math.BigDecimal;
import java.util.List;

/** Catálogo (Portfólio). Todos veem; administrador e gestor cadastram. */
@Service
@Transactional
public class ProdutoService {

    public record ProdutoReq(@Size(max = 40, message = "Código muito longo.") String codigo,
                             @NotBlank(message = "Informe o nome do produto.") @Size(max = 120, message = "Nome muito longo.") String nome,
                             @Size(max = 1000, message = "Descrição muito longa.") String descricao,
                             @DecimalMin(value = "0", message = "Preço inválido.") @Digits(integer = 13, fraction = 2, message = "Preço inválido.") BigDecimal precoMensal,
                             @DecimalMin(value = "0", message = "Preço inválido.") @Digits(integer = 13, fraction = 2, message = "Preço inválido.") BigDecimal precoInstalacao,
                             @Size(max = 20, message = "Unidade muito longa.") String unidade,
                             Boolean ativo) { }

    public record ProdutoDto(Long id, String codigo, String nome, String descricao, BigDecimal precoMensal,
                             BigDecimal precoInstalacao, String unidade, boolean ativo) {
        static ProdutoDto de(Produto p) {
            return new ProdutoDto(p.getId(), p.getCodigo(), p.getNome(), p.getDescricao(), p.getPrecoMensal(),
                    p.getPrecoInstalacao(), p.getUnidade(), p.isAtivo());
        }
    }

    private final ProdutoRepository repo;

    public ProdutoService(ProdutoRepository repo) {
        this.repo = repo;
    }

    @Transactional(readOnly = true)
    public List<ProdutoDto> listar(boolean incluirInativos) {
        return repo.listar(incluirInativos).stream().map(ProdutoDto::de).toList();
    }

    public ProdutoDto criar(ProdutoReq r) {
        Acesso.exigirGestao();
        Produto p = new Produto(r.nome().trim());
        preencher(p, r);
        return ProdutoDto.de(repo.save(p));
    }

    public ProdutoDto atualizar(Long id, ProdutoReq r) {
        Acesso.exigirGestao();
        Produto p = repo.buscar(id).orElseThrow(() -> NegocioException.naoEncontrado("Produto"));
        p.setNome(r.nome().trim());
        preencher(p, r);
        return ProdutoDto.de(p);
    }

    private static void preencher(Produto p, ProdutoReq r) {
        p.setCodigo(Referencias.texto(r.codigo()));
        p.setDescricao(Referencias.texto(r.descricao()));
        p.setPrecoMensal(r.precoMensal());
        p.setPrecoInstalacao(r.precoInstalacao());
        p.setUnidade(Referencias.texto(r.unidade()));
        if (r.ativo() != null) p.setAtivo(r.ativo());
    }
}
