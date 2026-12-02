package tech.vantia.crm.produto;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Tabela de preço livre: colunas e linhas definidas pela empresa (guardadas em JSON). */
@Entity
@Table(name = "tabelas_preco")
public class TabelaPreco extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120) private String nome;
    @Column(length = 1000) private String descricao;
    @Column(nullable = false, length = 8000) private String colunas;
    @Column(nullable = false, length = 1000000) private String linhas;
    @Column(nullable = false) private boolean ativo = true;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "atualizado_por") private Usuario atualizadoPor;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected TabelaPreco() { }

    public TabelaPreco(String nome) {
        this.nome = nome;
    }

    @PreUpdate
    void aoAtualizar() { atualizadoEm = LocalDateTime.now(); }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getDescricao() { return descricao; }
    public void setDescricao(String descricao) { this.descricao = descricao; }
    public String getColunas() { return colunas; }
    public void setColunas(String colunas) { this.colunas = colunas; }
    public String getLinhas() { return linhas; }
    public void setLinhas(String linhas) { this.linhas = linhas; }
    public boolean isAtivo() { return ativo; }
    public void setAtivo(boolean ativo) { this.ativo = ativo; }
    public Usuario getAtualizadoPor() { return atualizadoPor; }
    public void setAtualizadoPor(Usuario atualizadoPor) { this.atualizadoPor = atualizadoPor; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }
}
