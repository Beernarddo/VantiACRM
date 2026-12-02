package tech.vantia.crm.lead;

import jakarta.persistence.*;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/**
 * Lead = interessado ainda não qualificado (mesmas colunas da tabela de leads que o Nexo puxa).
 * Quando qualifica, vira oportunidade ("Gerar oportunidade") e fica CONVERTIDO.
 */
@Entity
@Table(name = "leads")
public class Lead extends EntidadeDaEmpresa {

    public enum Status { NOVO, EM_CONTATO, QUALIFICADO, CONVERTIDO, DESCARTADO }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "codigo_externo", length = 80) private String codigoExterno;
    @Column(name = "razao_social", nullable = false, length = 160) private String razaoSocial;
    @Column(length = 20) private String cnpj;
    @Column(name = "contato_nome", length = 120) private String contatoNome;
    @Column(length = 30) private String telefone;
    @Column(length = 160) private String email;
    @Column(length = 120) private String interesse;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private Status status = Status.NOVO;

    @Column(length = 80) private String campanha;
    @Column(length = 60) private String origem;
    @Column(length = 2000) private String observacoes;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "responsavel_id")
    private Usuario responsavel;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @Column(name = "oportunidade_id") private Long oportunidadeId;
    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected Lead() { }

    public Lead(String razaoSocial, Usuario responsavel) {
        this.razaoSocial = razaoSocial;
        this.responsavel = responsavel;
    }

    @Column(name = "busca_telefone", length = 40) private String buscaTelefone;

    @PreUpdate
    void aoAtualizar() { atualizadoEm = LocalDateTime.now(); indexar(); }

    @PrePersist
    void aoCriar() { indexar(); }

    private void indexar() {
        buscaTelefone = telefone == null ? null : telefone.replaceAll("\\D", "");
    }

    public Long getId() { return id; }
    public String getCodigoExterno() { return codigoExterno; }
    public void setCodigoExterno(String codigoExterno) { this.codigoExterno = codigoExterno; }
    public String getRazaoSocial() { return razaoSocial; }
    public void setRazaoSocial(String razaoSocial) { this.razaoSocial = razaoSocial; }
    public String getCnpj() { return cnpj; }
    public void setCnpj(String cnpj) { this.cnpj = cnpj; }
    public String getContatoNome() { return contatoNome; }
    public void setContatoNome(String contatoNome) { this.contatoNome = contatoNome; }
    public String getTelefone() { return telefone; }
    public void setTelefone(String telefone) { this.telefone = telefone; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getInteresse() { return interesse; }
    public void setInteresse(String interesse) { this.interesse = interesse; }
    public Status getStatus() { return status; }
    public void setStatus(Status status) { this.status = status; }
    public String getCampanha() { return campanha; }
    public void setCampanha(String campanha) { this.campanha = campanha; }
    public String getOrigem() { return origem; }
    public void setOrigem(String origem) { this.origem = origem; }
    public String getObservacoes() { return observacoes; }
    public void setObservacoes(String observacoes) { this.observacoes = observacoes; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao organizacao) { this.organizacao = organizacao; }
    public Long getOportunidadeId() { return oportunidadeId; }
    public void setOportunidadeId(Long oportunidadeId) { this.oportunidadeId = oportunidadeId; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }

    /** Valores dos campos personalizados (JSON {"<id do campo>": valor}). */
    @Column(length = 8000) private String extras;

    public String getExtras() { return extras; }
    public void setExtras(String extras) { this.extras = extras; }
}
