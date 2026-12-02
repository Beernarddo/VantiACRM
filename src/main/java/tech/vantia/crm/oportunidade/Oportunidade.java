package tech.vantia.crm.oportunidade;

import jakarta.persistence.*;
import tech.vantia.crm.contato.Contato;
import tech.vantia.crm.funil.Etapa;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

@Entity
@Table(name = "oportunidades")
public class Oportunidade extends EntidadeDaEmpresa {

    public enum Status { ABERTA, GANHA, PERDIDA }

    /** Categoria da previsão de vendas (vazio = PIPELINE). */
    public enum Categoria { PIPELINE, MELHOR_CASO, COMPROMISSO, OMITIDA }

    /** Aprovação de desconto da proposta. */
    public enum Aprovacao { PENDENTE, APROVADA, RECUSADA }

    @Enumerated(EnumType.STRING) @Column(name = "categoria_previsao", length = 12) private Categoria categoria;
    @Enumerated(EnumType.STRING) @Column(name = "aprovacao_status", length = 10) private Aprovacao aprovacao;
    @Column(name = "aprovacao_desconto", precision = 5, scale = 2) private BigDecimal aprovacaoDesconto;
    @Column(name = "aprovacao_por_id") private Long aprovacaoPorId;
    @Column(name = "aprovacao_em") private LocalDateTime aprovacaoEm;
    @Column(name = "aprovacao_obs", length = 300) private String aprovacaoObs;

    public Categoria getCategoria() { return categoria == null ? Categoria.PIPELINE : categoria; }
    public void setCategoria(Categoria categoria) { this.categoria = categoria; }
    public Aprovacao getAprovacao() { return aprovacao; }
    public void setAprovacao(Aprovacao aprovacao) { this.aprovacao = aprovacao; }
    public BigDecimal getAprovacaoDesconto() { return aprovacaoDesconto; }
    public void setAprovacaoDesconto(BigDecimal aprovacaoDesconto) { this.aprovacaoDesconto = aprovacaoDesconto; }
    public Long getAprovacaoPorId() { return aprovacaoPorId; }
    public void setAprovacaoPorId(Long aprovacaoPorId) { this.aprovacaoPorId = aprovacaoPorId; }
    public LocalDateTime getAprovacaoEm() { return aprovacaoEm; }
    public void setAprovacaoEm(LocalDateTime aprovacaoEm) { this.aprovacaoEm = aprovacaoEm; }
    public String getAprovacaoObs() { return aprovacaoObs; }
    public void setAprovacaoObs(String aprovacaoObs) { this.aprovacaoObs = aprovacaoObs; }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160) private String titulo;
    @Column(nullable = false, precision = 15, scale = 2) private BigDecimal valor = BigDecimal.ZERO;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "etapa_id")
    private Etapa etapa;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 10)
    private Status status = Status.ABERTA;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "contato_id")
    private Contato contato;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "responsavel_id")
    private Usuario responsavel;

    /** Id da oportunidade no CRM de origem (integração). Único por empresa. */
    @Column(name = "codigo_externo", length = 80) private String codigoExterno;
    @Column(length = 120) private String produto;
    /** Nova venda, Upgrade, Renovação... */
    @Column(length = 30) private String tipo;
    @Column(precision = 15, scale = 2) private BigDecimal mensalidade;
    @Column(precision = 15, scale = 2) private BigDecimal instalacao;
    @Column(name = "lead_id") private Long leadId;
    /** Prazo do contrato em meses (usado no total da proposta). */
    @Column(name = "prazo_meses") private Integer prazoMeses;

    public Integer getPrazoMeses() { return prazoMeses; }
    public void setPrazoMeses(Integer prazoMeses) { this.prazoMeses = prazoMeses; }

    @Column(name = "previsao_fechamento") private LocalDate previsaoFechamento;
    @Column(length = 60) private String origem;
    /** Detalhe livre da perda; o motivo (da lista da empresa) fica em motivoPerda. */
    @Column(name = "detalhe_perda", length = 500) private String detalhePerda;

    public String getDetalhePerda() { return detalhePerda; }
    public void setDetalhePerda(String detalhePerda) { this.detalhePerda = detalhePerda; }
    @Column(name = "motivo_perda", length = 200) private String motivoPerda;
    @Column(name = "etapa_desde", nullable = false) private LocalDateTime etapaDesde = LocalDateTime.now();
    @Column(name = "fechada_em") private LocalDateTime fechadaEm;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected Oportunidade() { }

    public Oportunidade(String titulo, Etapa etapa, Usuario responsavel) {
        this.titulo = titulo;
        this.etapa = etapa;
        this.responsavel = responsavel;
    }

    @PreUpdate
    void aoAtualizar() { atualizadoEm = LocalDateTime.now(); }

    public Long getId() { return id; }
    public String getTitulo() { return titulo; }
    public void setTitulo(String titulo) { this.titulo = titulo; }
    public BigDecimal getValor() { return valor; }
    public void setValor(BigDecimal valor) { this.valor = valor; }
    public Etapa getEtapa() { return etapa; }
    public void setEtapa(Etapa etapa) { this.etapa = etapa; this.etapaDesde = LocalDateTime.now(); }
    public Status getStatus() { return status; }
    public void setStatus(Status status) { this.status = status; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao organizacao) { this.organizacao = organizacao; }
    public Contato getContato() { return contato; }
    public void setContato(Contato contato) { this.contato = contato; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public String getCodigoExterno() { return codigoExterno; }
    public void setCodigoExterno(String codigoExterno) { this.codigoExterno = codigoExterno; }
    public String getProduto() { return produto; }
    public void setProduto(String produto) { this.produto = produto; }
    public String getTipo() { return tipo; }
    public void setTipo(String tipo) { this.tipo = tipo; }
    public BigDecimal getMensalidade() { return mensalidade; }
    public void setMensalidade(BigDecimal mensalidade) { this.mensalidade = mensalidade; }
    public BigDecimal getInstalacao() { return instalacao; }
    public void setInstalacao(BigDecimal instalacao) { this.instalacao = instalacao; }
    public Long getLeadId() { return leadId; }
    public void setLeadId(Long leadId) { this.leadId = leadId; }
    public LocalDate getPrevisaoFechamento() { return previsaoFechamento; }
    public void setPrevisaoFechamento(LocalDate previsaoFechamento) { this.previsaoFechamento = previsaoFechamento; }
    public String getOrigem() { return origem; }
    public void setOrigem(String origem) { this.origem = origem; }
    public String getMotivoPerda() { return motivoPerda; }
    public void setMotivoPerda(String motivoPerda) { this.motivoPerda = motivoPerda; }
    public LocalDateTime getEtapaDesde() { return etapaDesde; }
    public LocalDateTime getFechadaEm() { return fechadaEm; }
    public void setFechadaEm(LocalDateTime fechadaEm) { this.fechadaEm = fechadaEm; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }

    /** Valores dos campos personalizados (JSON {"<id do campo>": valor}). */
    @Column(length = 8000) private String extras;

    public String getExtras() { return extras; }
    public void setExtras(String extras) { this.extras = extras; }
}
