package tech.vantia.crm.organizacao;

import jakarta.persistence.*;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Empresa para quem a equipe vende (o "cliente do cliente"). */
@Entity
@Table(name = "organizacoes")
public class Organizacao extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160) private String nome;
    @Column(length = 20) private String documento;
    @Column(length = 30) private String telefone;
    @Column(length = 160) private String email;
    @Column(length = 160) private String site;
    @Column(length = 80) private String cidade;
    @Column(length = 2) private String uf;
    @Column(length = 2000) private String observacoes;

    public enum Situacao { PROSPECT, CLIENTE, INATIVO }

    @Column(name = "nome_fantasia", length = 160) private String nomeFantasia;
    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20) private Situacao situacao = Situacao.PROSPECT;
    @Column(length = 80) private String segmento;
    @Column(length = 300) private String endereco;
    @Column(name = "cliente_desde") private java.time.LocalDate clienteDesde;

    // Pós-venda (mesmos campos do Nexo)
    @Column(length = 20) private String farol;
    @Column(length = 20) private String periodicidade;
    @Column(name = "status_pos_venda", length = 80) private String statusPosVenda;
    @Column(precision = 15, scale = 2) private java.math.BigDecimal potencial;
    @Column(name = "share_pct", precision = 6, scale = 2) private java.math.BigDecimal share;
    @Column(name = "quantidade_pa") private Integer quantidadePa;
    @Column(name = "comentario_pos_venda", length = 3000) private String comentarioPosVenda;
    /** Data do relacionamento mais recente (mantida pelo RelacionamentoService). */
    @Column(name = "ultimo_contato") private java.time.LocalDate ultimoContato;
    @Column(name = "busca_telefones", length = 80) private String buscaTelefones;
    /** Empresa-mãe (matriz) desta, quando é filial. */
    @Column(name = "matriz_id") private Long matrizId;

    public Long getMatrizId() { return matrizId; }
    public void setMatrizId(Long matrizId) { this.matrizId = matrizId; }

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "responsavel_id")
    private Usuario responsavel;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected Organizacao() { }

    public Organizacao(String nome) {
        this.nome = nome;
    }

    @PreUpdate
    void aoAtualizar() { atualizadoEm = LocalDateTime.now(); indexarTelefone(); }

    @PrePersist
    void aoCriar() { indexarTelefone(); }

    private void indexarTelefone() {
        buscaTelefones = telefone == null ? null : telefone.replaceAll("\\D", "");
    }

    public String getNomeFantasia() { return nomeFantasia; }
    public void setNomeFantasia(String v) { this.nomeFantasia = v; }
    public Situacao getSituacao() { return situacao; }
    public void setSituacao(Situacao v) { this.situacao = v; }
    public String getSegmento() { return segmento; }
    public void setSegmento(String v) { this.segmento = v; }
    public String getEndereco() { return endereco; }
    public void setEndereco(String v) { this.endereco = v; }
    public java.time.LocalDate getClienteDesde() { return clienteDesde; }
    public void setClienteDesde(java.time.LocalDate v) { this.clienteDesde = v; }
    public String getFarol() { return farol; }
    public void setFarol(String v) { this.farol = v; }
    public String getPeriodicidade() { return periodicidade; }
    public void setPeriodicidade(String v) { this.periodicidade = v; }
    public String getStatusPosVenda() { return statusPosVenda; }
    public void setStatusPosVenda(String v) { this.statusPosVenda = v; }
    public java.math.BigDecimal getPotencial() { return potencial; }
    public void setPotencial(java.math.BigDecimal v) { this.potencial = v; }
    public java.math.BigDecimal getShare() { return share; }
    public void setShare(java.math.BigDecimal v) { this.share = v; }
    public Integer getQuantidadePa() { return quantidadePa; }
    public void setQuantidadePa(Integer v) { this.quantidadePa = v; }
    public String getComentarioPosVenda() { return comentarioPosVenda; }
    public void setComentarioPosVenda(String v) { this.comentarioPosVenda = v; }
    public java.time.LocalDate getUltimoContato() { return ultimoContato; }
    public void setUltimoContato(java.time.LocalDate v) { this.ultimoContato = v; }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getDocumento() { return documento; }
    public void setDocumento(String documento) { this.documento = documento; }
    public String getTelefone() { return telefone; }
    public void setTelefone(String telefone) { this.telefone = telefone; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getSite() { return site; }
    public void setSite(String site) { this.site = site; }
    public String getCidade() { return cidade; }
    public void setCidade(String cidade) { this.cidade = cidade; }
    public String getUf() { return uf; }
    public void setUf(String uf) { this.uf = uf; }
    public String getObservacoes() { return observacoes; }
    public void setObservacoes(String observacoes) { this.observacoes = observacoes; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }

    /** Valores dos campos personalizados (JSON {"<id do campo>": valor}). */
    @Column(length = 8000) private String extras;

    public String getExtras() { return extras; }
    public void setExtras(String extras) { this.extras = extras; }
}
