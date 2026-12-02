package tech.vantia.crm.contato;

import jakarta.persistence.*;
import tech.vantia.crm.organizacao.Organizacao;
import tech.vantia.crm.tenant.EntidadeDaEmpresa;
import tech.vantia.crm.usuario.Usuario;

import java.time.LocalDateTime;

/** Pessoa com quem a equipe fala. Pode estar ligada a uma organização. */
@Entity
@Table(name = "contatos")
public class Contato extends EntidadeDaEmpresa {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120) private String nome;
    @Column(length = 160) private String email;
    @Column(length = 30) private String telefone;
    @Column(length = 80) private String cargo;
    @Column(length = 2000) private String observacoes;
    @Column(length = 80) private String departamento;
    @Column(length = 30) private String celular;
    @Column(length = 10) private String ramal;
    // Papéis do contato na empresa cliente (como no CRM que o Nexo lê).
    @Column(name = "papel_legal", nullable = false) private boolean papelLegal;
    @Column(name = "papel_cobranca", nullable = false) private boolean papelCobranca;
    @Column(name = "papel_autorizacao", nullable = false) private boolean papelAutorizacao;
    @Column(name = "papel_instalacao", nullable = false) private boolean papelInstalacao;
    /** Só dígitos de telefone e celular, para a busca por número. */
    @Column(name = "busca_telefones", length = 80) private String buscaTelefones;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "organizacao_id")
    private Organizacao organizacao;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "responsavel_id")
    private Usuario responsavel;

    @Column(name = "criado_em", nullable = false) private LocalDateTime criadoEm = LocalDateTime.now();
    @Column(name = "atualizado_em", nullable = false) private LocalDateTime atualizadoEm = LocalDateTime.now();

    protected Contato() { }

    public Contato(String nome) {
        this.nome = nome;
    }

    @PreUpdate
    void aoAtualizar() { atualizadoEm = LocalDateTime.now(); indexarTelefones(); }

    @PrePersist
    void aoCriar() { indexarTelefones(); }

    private void indexarTelefones() {
        String t = ((telefone == null ? "" : telefone) + " " + (celular == null ? "" : celular)).replaceAll("[^\\d ]", "").trim();
        buscaTelefones = t.isEmpty() ? null : t;
    }

    public String getDepartamento() { return departamento; }
    public void setDepartamento(String v) { this.departamento = v; }
    public String getCelular() { return celular; }
    public void setCelular(String v) { this.celular = v; }
    public String getRamal() { return ramal; }
    public void setRamal(String v) { this.ramal = v; }
    public boolean isPapelLegal() { return papelLegal; }
    public void setPapelLegal(boolean v) { this.papelLegal = v; }
    public boolean isPapelCobranca() { return papelCobranca; }
    public void setPapelCobranca(boolean v) { this.papelCobranca = v; }
    public boolean isPapelAutorizacao() { return papelAutorizacao; }
    public void setPapelAutorizacao(boolean v) { this.papelAutorizacao = v; }
    public boolean isPapelInstalacao() { return papelInstalacao; }
    public void setPapelInstalacao(boolean v) { this.papelInstalacao = v; }

    public Long getId() { return id; }
    public String getNome() { return nome; }
    public void setNome(String nome) { this.nome = nome; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getTelefone() { return telefone; }
    public void setTelefone(String telefone) { this.telefone = telefone; }
    public String getCargo() { return cargo; }
    public void setCargo(String cargo) { this.cargo = cargo; }
    public String getObservacoes() { return observacoes; }
    public void setObservacoes(String observacoes) { this.observacoes = observacoes; }
    public Organizacao getOrganizacao() { return organizacao; }
    public void setOrganizacao(Organizacao organizacao) { this.organizacao = organizacao; }
    public Usuario getResponsavel() { return responsavel; }
    public void setResponsavel(Usuario responsavel) { this.responsavel = responsavel; }
    public LocalDateTime getCriadoEm() { return criadoEm; }
    public LocalDateTime getAtualizadoEm() { return atualizadoEm; }

    /** Valores dos campos personalizados (JSON {"<id do campo>": valor}). */
    @Column(length = 8000) private String extras;

    public String getExtras() { return extras; }
    public void setExtras(String extras) { this.extras = extras; }
}
