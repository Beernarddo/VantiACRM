package tech.vantia.crm.produto;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/** Item do catálogo (Portfólio): o que a empresa vende, com preço de tabela. */
@Entity
@Table(name = "produtos")
public class Produto extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(length = 40) private String codigo;
    @Column(nullable = false, length = 120) private String nome;
    @Column(length = 1000) private String descricao;
    @Column(name = "preco_mensal", precision = 15, scale = 2) private BigDecimal precoMensal;
    @Column(name = "preco_instalacao", precision = 15, scale = 2) private BigDecimal precoInstalacao;
    @Column(length = 20) private String unidade;
    @Column(nullable = false) private boolean ativo = true;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();

    protected Produto() { }

    public Produto(String nome) {
        this.nome = nome;
    }

    public Long getId() { return id; }
    public String getCodigo() { return codigo; }
    public void setCodigo(String codigo) { this.codigo = codigo; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getDescricao() { return descricao; }
    public void setDescricao(String descricao) { this.descricao = descricao; }
    public BigDecimal getPrecoMensal() { return precoMensal; }
    public void setPrecoMensal(BigDecimal precoMensal) { this.precoMensal = precoMensal; }
    public BigDecimal getPrecoInstalacao() { return precoInstalacao; }
    public void setPrecoInstalacao(BigDecimal precoInstalacao) { this.precoInstalacao = precoInstalacao; }
    public String getUnidade() { return unidade; }
    public void setUnidade(String unidade) { this.unidade = unidade; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
}
