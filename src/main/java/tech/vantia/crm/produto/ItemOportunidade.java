package tech.vantia.crm.produto;

import jakarta.persistence.*;
import tech.vantia.crm.oportunidade.Oportunidade;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.math.BigDecimal;

/** Linha da proposta de uma oportunidade (produto do catálogo ou item avulso). */
@Entity
@Table(name = "oportunidade_itens")
public class ItemOportunidade extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "oportunidade_id")
    private Oportunidade oportunidade;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "produto_id")
    private Produto produto;

    @Column(nullable = false, length = 160) private String descricao;
    @Column(nullable = false, precision = 12, scale = 2) private BigDecimal quantidade;
    @Column(name = "preco_mensal", nullable = false, precision = 15, scale = 2) private BigDecimal precoMensal = BigDecimal.ZERO;
    @Column(name = "preco_instalacao", nullable = false, precision = 15, scale = 2) private BigDecimal precoInstalacao = BigDecimal.ZERO;
    @Column(name = "desconto_pct", nullable = false, precision = 5, scale = 2) private BigDecimal descontoPct = BigDecimal.ZERO;
    @Column(nullable = false) private int ordem;

    protected ItemOportunidade() { }

    public ItemOportunidade(Oportunidade oportunidade, Produto produto, String descricao, BigDecimal quantidade,
                            BigDecimal precoMensal, BigDecimal precoInstalacao, BigDecimal descontoPct, int ordem) {
        this.oportunidade = oportunidade;
        this.produto = produto;
        this.descricao = descricao;
        this.quantidade = quantidade;
        this.precoMensal = precoMensal;
        this.precoInstalacao = precoInstalacao;
        this.descontoPct = descontoPct;
        this.ordem = ordem;
    }

    public Long getId() { return id; }
    public Oportunidade getOportunidade() { return oportunidade; }
    public Produto getProduto() { return produto; }
    public String getDescricao() { return descricao; }
    public BigDecimal getQuantidade() { return quantidade; }
    public BigDecimal getPrecoMensal() { return precoMensal; }
    public BigDecimal getPrecoInstalacao() { return precoInstalacao; }
    public BigDecimal getDescontoPct() { return descontoPct; }
    public int getOrdem() { return ordem; }
}
